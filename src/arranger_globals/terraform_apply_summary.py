"""Whether a Terraform apply mutated resources.

The source is the JSON UI record ``change_summary`` (``terraform apply -json``).
cdktf prints only that record's ``@message``, and Terraform keeps the apply
sentence stable for HCP Terraform, so the same counts are read from it when
the JSON record is no longer in the captured output. No record and no sentence
means unknown, not "nothing changed".
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import TextIO

_ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
_APPLY_COUNTS = ("add", "change", "remove")
# Import is part of the sentence only when it is non-zero. Terraform 1.13
# change_summary.go: this wording is a public interface for HCP Terraform.
_APPLY_SENTENCE = re.compile(
    r"Apply complete! Resources: (?:(\d+) imported, )?(\d+) added, (\d+) changed, (\d+) destroyed\."
)


@dataclass(frozen=True)
class ApplyChangeSummary:
    added: int
    changed: int
    destroyed: int
    imported: int

    @property
    def mutated(self) -> bool:
        return any((self.added, self.changed, self.destroyed, self.imported))

    def as_payload(self) -> dict[str, int | bool]:
        return {
            "changed": self.mutated,
            "resources_added": self.added,
            "resources_changed": self.changed,
            "resources_destroyed": self.destroyed,
            "resources_imported": self.imported,
        }


def parse_apply_change_summary(stream: str) -> ApplyChangeSummary | None:
    """Last apply summary in a Terraform stream.

    A JSON ``change_summary`` with ``operation: apply`` wins on its own line.
    Otherwise the line must contain Terraform's ``Apply complete!`` sentence.
    """
    found: ApplyChangeSummary | None = None
    for line in stream.splitlines():
        summary = _summary_from_line(line)
        if summary is not None:
            found = summary
    return found


def render_terraform_json_ui_line(line: str) -> str | None:
    """Human text for one JSON UI line. None when the line is not one.

    ``@message`` is only the summary. Diagnostics keep their detail, resource
    address, and source snippet. A change keeps its attribute diff.
    """
    record = _ui_record(line)
    if record is None or "type" not in record or "@message" not in record:
        return None
    message = record["@message"]
    if not isinstance(message, str):
        return None
    extra = _diagnostic_lines(record) + _plan_diff_lines(record)
    if message and extra:
        return message + "\n" + "\n".join(extra)
    if message:
        return message
    if extra:
        return "\n".join(extra)
    return ""


class TerraformJsonUiStream:
    """Show Terraform JSON UI as readable lines while the process runs."""

    def __init__(self, sink: TextIO):
        self._sink = sink
        self._pending = ""

    def write(self, data: str) -> int:
        self._pending += data
        lines = self._pending.split("\n")
        self._pending = lines.pop()
        for line in lines:
            self._write_line(line)
        return len(data)

    def flush(self) -> None:
        self._sink.flush()

    def close(self) -> None:
        if self._pending:
            self._write_line(self._pending)
            self._pending = ""
        self.flush()

    def _write_line(self, line: str) -> None:
        rendered = render_terraform_json_ui_line(line)
        # A JSON UI record with an empty message is bookkeeping, not a log line.
        if rendered is not None:
            if rendered:
                self._sink.write(rendered + "\n")
            return
        self._sink.write(line + "\n")


def _diagnostic_lines(record: dict) -> list[str]:
    lines: list[str] = []
    for key in ("diagnostic", "policy_diagnostic"):
        if key in record and isinstance(record[key], dict):
            lines.extend(_one_diagnostic(record[key]))
    return lines


def _one_diagnostic(diagnostic: dict) -> list[str]:
    lines: list[str] = []
    if "range" in diagnostic and isinstance(diagnostic["range"], dict):
        location = _source_location(diagnostic["range"])
        if location:
            lines.append(location)
    if "snippet" in diagnostic and isinstance(diagnostic["snippet"], dict):
        lines.extend(_snippet_lines(diagnostic["snippet"]))
    detail = diagnostic["detail"] if "detail" in diagnostic else ""
    if isinstance(detail, str) and detail:
        lines.append(detail)
    address = diagnostic["address"] if "address" in diagnostic else ""
    if isinstance(address, str) and address:
        lines.append(address)
    return lines


def _source_location(source_range: dict) -> str | None:
    if "filename" not in source_range or not isinstance(source_range["filename"], str):
        return None
    filename = source_range["filename"]
    if "start" not in source_range or not isinstance(source_range["start"], dict):
        return filename
    start = source_range["start"]
    if "line" not in start or not _count(start["line"]):
        return filename
    return f"{filename}:{start['line']}"


def _snippet_lines(snippet: dict) -> list[str]:
    lines: list[str] = []
    context = snippet["context"] if "context" in snippet else ""
    if isinstance(context, str) and context:
        lines.append(context)
    code = snippet["code"] if "code" in snippet else ""
    if isinstance(code, str) and code:
        lines.append(code)
    if "values" not in snippet or not isinstance(snippet["values"], list):
        return lines
    for item in snippet["values"]:
        if not isinstance(item, dict):
            continue
        if "traversal" not in item or "statement" not in item:
            continue
        traversal = item["traversal"]
        statement = item["statement"]
        if isinstance(traversal, str) and isinstance(statement, str):
            lines.append(f"{traversal} {statement}")
    return lines


def _plan_diff_lines(record: dict) -> list[str]:
    lines: list[str] = []
    if "change" in record and isinstance(record["change"], dict):
        lines.extend(_change_lines(record["change"], ""))
    for block in _resource_change_blocks(record):
        for item in block:
            if (
                not isinstance(item, dict)
                or "change" not in item
                or not isinstance(item["change"], dict)
            ):
                continue
            address = item["address"] if "address" in item else ""
            if not isinstance(address, str):
                address = ""
            lines.extend(_change_lines(item["change"], address))
    return lines


def _resource_change_blocks(record: dict) -> list[list]:
    blocks: list[list] = []
    if "resource_changes" in record and isinstance(record["resource_changes"], list):
        blocks.append(record["resource_changes"])
    if "test_plan" not in record or not isinstance(record["test_plan"], dict):
        return blocks
    plan = record["test_plan"]
    if "resource_changes" in plan and isinstance(plan["resource_changes"], list):
        blocks.append(plan["resource_changes"])
    return blocks


def _change_lines(change: dict, address: str) -> list[str]:
    body: list[str] = []
    reason = change["reason"] if "reason" in change else ""
    if isinstance(reason, str) and reason:
        body.append(reason)
    if "previous_resource" in change and isinstance(change["previous_resource"], dict):
        previous = change["previous_resource"]
        previous_addr = previous["addr"] if "addr" in previous else ""
        if isinstance(previous_addr, str) and previous_addr:
            body.append(previous_addr)
    body.extend(_attribute_diff_lines(change))
    if not body:
        return []
    if address:
        return [address, *body]
    return body


def _attribute_diff_lines(change: dict) -> list[str]:
    if (
        "before" not in change
        and "after" not in change
        and "after_unknown" not in change
    ):
        return []
    before = change["before"] if "before" in change else None
    after = change["after"] if "after" in change else None
    before_sensitive = (
        change["before_sensitive"] if "before_sensitive" in change else False
    )
    after_sensitive = (
        change["after_sensitive"] if "after_sensitive" in change else False
    )
    after_unknown = change["after_unknown"] if "after_unknown" in change else False
    return _diff_lines(
        before, after, before_sensitive, after_sensitive, after_unknown, ""
    )


def _diff_lines(
    before: object,
    after: object,
    before_sensitive: object,
    after_sensitive: object,
    after_unknown: object,
    prefix: str,
) -> list[str]:
    if before_sensitive is True or after_sensitive is True:
        if before != after:
            return [f"~ {prefix or '(value)'} = (sensitive)"]
        return []
    if after_unknown is True:
        return [f"~ {prefix or '(value)'} = (known after apply)"]
    if isinstance(before, dict) and isinstance(after, dict):
        return _diff_dicts(
            before, after, before_sensitive, after_sensitive, after_unknown, prefix
        )
    if before is None and isinstance(after, dict):
        return _diff_dicts(
            {},
            after,
            {},
            after_sensitive if isinstance(after_sensitive, dict) else {},
            after_unknown if isinstance(after_unknown, dict) else {},
            prefix,
        )
    if after is None and isinstance(before, dict):
        return _diff_dicts(
            before,
            {},
            before_sensitive if isinstance(before_sensitive, dict) else {},
            {},
            {},
            prefix,
        )
    if isinstance(after_unknown, dict) and not isinstance(before, dict):
        return _diff_dicts({}, {}, {}, {}, after_unknown, prefix)
    if before == after:
        return []
    if prefix:
        return [f"~ {prefix} = {_shown(before)} -> {_shown(after)}"]
    return [f"~ {_shown(before)} -> {_shown(after)}"]


def _diff_dicts(
    before: dict,
    after: dict,
    before_sensitive: object,
    after_sensitive: object,
    after_unknown: object,
    prefix: str,
) -> list[str]:
    unknown_keys = set(after_unknown) if isinstance(after_unknown, dict) else set()
    lines: list[str] = []
    for key in sorted(set(before) | set(after) | unknown_keys):
        path = f"{prefix}.{key}" if prefix else str(key)
        before_has = key in before
        after_has = key in after
        before_value = before[key] if before_has else None
        after_value = after[key] if after_has else None
        before_mark = _mark(before_sensitive, key)
        after_mark = _mark(after_sensitive, key)
        unknown_mark = _mark(after_unknown, key)
        if before_has and after_has:
            lines.extend(
                _diff_lines(
                    before_value,
                    after_value,
                    before_mark,
                    after_mark,
                    unknown_mark,
                    path,
                )
            )
        elif after_has:
            lines.append(_added_line(path, after_value, after_mark, unknown_mark))
        elif before_has:
            lines.append(_removed_line(path, before_value, before_mark))
        elif unknown_mark is True:
            lines.append(f"+ {path} = (known after apply)")
        elif isinstance(unknown_mark, dict):
            lines.extend(_diff_dicts({}, {}, {}, {}, unknown_mark, path))
    return lines


def _mark(marks: object, key: object) -> object:
    if isinstance(marks, dict) and key in marks:
        return marks[key]
    return False


def _added_line(path: str, value: object, sensitive: object, unknown: object) -> str:
    if sensitive is True:
        return f"+ {path} = (sensitive)"
    if unknown is True:
        return f"+ {path} = (known after apply)"
    return f"+ {path} = {_shown(value)}"


def _removed_line(path: str, value: object, sensitive: object) -> str:
    if sensitive is True:
        return f"- {path} = (sensitive)"
    return f"- {path} = {_shown(value)}"


def _shown(value: object) -> str:
    return json.dumps(value, sort_keys=True, default=str)


def _summary_from_line(line: str) -> ApplyChangeSummary | None:
    record = _ui_record(line)
    if record is not None and "type" in record and record["type"] == "change_summary":
        return _summary_from_record(record)
    return _summary_from_sentence(line)


def _summary_from_sentence(line: str) -> ApplyChangeSummary | None:
    text = _ANSI.sub("", line)
    found = _APPLY_SENTENCE.search(text)
    if found is None:
        return None
    imported = int(found.group(1)) if found.group(1) is not None else 0
    return ApplyChangeSummary(
        added=int(found.group(2)),
        changed=int(found.group(3)),
        destroyed=int(found.group(4)),
        imported=imported,
    )


def _summary_from_record(record: dict) -> ApplyChangeSummary | None:
    if "changes" not in record or not isinstance(record["changes"], dict):
        return None
    changes = record["changes"]
    if "operation" not in changes or changes["operation"] != "apply":
        return None
    counts: dict[str, int] = {}
    for name in _APPLY_COUNTS:
        if name not in changes or not _count(changes[name]):
            return None
        counts[name] = changes[name]
    # Terraform before 1.5 omits import. A present non-integer is not a summary.
    if "import" not in changes:
        imported = 0
    elif not _count(changes["import"]):
        return None
    else:
        imported = changes["import"]
    return ApplyChangeSummary(
        added=counts["add"],
        changed=counts["change"],
        destroyed=counts["remove"],
        imported=imported,
    )


def _count(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _ui_record(line: str) -> dict | None:
    text = _ANSI.sub("", line).strip()
    start = text.find("{")
    if start < 0:
        return None
    try:
        record = json.loads(text[start:])
    except json.JSONDecodeError:
        return None
    if not isinstance(record, dict):
        return None
    return record
