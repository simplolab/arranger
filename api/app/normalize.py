"""Shape adapters between raw metadata rows and the UI contract.

Producers (docker build, k8s deploy, terraform) write slightly different
payloads. The UI renders one row template, so the differences are ironed out
here rather than in the frontend.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Iterable
from zoneinfo import ZoneInfo

TERMINAL_STATUSES = frozenset({"succeeded", "failed"})

# Values are never rendered and only bloat list responses.
_STRIPPED_EXECUTION_KEYS = ("cli_argv",)


def short_initiator(initiator: str | None) -> str | None:
    """Turn an IAM/STS ARN into the part a human recognizes.

    `…:user/y.gritsuk` -> `y.gritsuk`; assumed roles keep the role rather than the
    session name, because CodeBuild sessions are all called `CallerIdentity`.
    """
    if not initiator or not initiator.startswith("arn:"):
        return initiator
    resource = initiator.split(":", 5)[-1]
    parts = [part for part in resource.split("/") if part]
    if not parts:
        return initiator
    if parts[0] == "assumed-role" and len(parts) >= 2:
        role = parts[1]
        # Every tenant has its own build role; the tenant is already in the payload.
        return "codebuild" if role.startswith("codebuild-role") else role
    return parts[-1]


_CHANNEL_PREFIXES = ("slack:", "local:")
_PIPELINE_INITIATORS = frozenset({"gitlab-ci", "codebuild"})

# Every chain origin channel arranger writes (`ORIGIN_CHANNELS`), as the user
# catalog groups them. Read by key: an unknown channel fails here, not as "other".
_ORIGIN_CHANNEL = {
    "api": "other",
    "codebuild": "pipeline",
    "gitlab": "pipeline",
    "local": "local",
    "operator": "other",
    "schedule": "pipeline",
    "slack": "slack",
}


def channel_initiator(initiator: str | None, mode: str | None) -> str | None:
    """Label a laptop run `local:<who>`. Slack is already stored as `slack:<who>`.

    Only when `mode` is already `local`. Empty names stay empty. Pipeline tokens
    and names that already have a channel prefix are left alone. GitLab runner
    OS users (`gitlab-ci-temp`, `local:gitlab-ci-temp`) are the pipeline, shown
    as `gitlab-ci`.
    """
    if initiator is None:
        return None
    name = initiator.strip()
    if not name:
        return ""
    lowered = name.lower()
    bare = name[6:] if lowered.startswith("local:") else name
    if bare.lower().startswith("gitlab-ci"):
        return "gitlab-ci"
    if lowered.startswith(_CHANNEL_PREFIXES) or lowered in _PIPELINE_INITIATORS:
        return name
    if mode == "local":
        return f"local:{name}"
    return name


def normalize_services(raw: Any) -> list[str]:
    """`"a, b"`, `"a"`, `["a"]`, `None` -> `["a", "b"]` / `["a"]` / `[]`."""
    if raw is None or raw == "":
        return []
    if isinstance(raw, list):
        return [str(item).strip() for item in raw if str(item).strip()]
    return [part.strip() for part in str(raw).split(",") if part.strip()]


def normalize_payload(payload: dict[str, Any] | None) -> dict[str, Any]:
    payload = dict(payload or {})
    # Only a task that names services has this key. Ansible and Terraform runs
    # do not, and inventing an empty list makes them look like a k8s deploy
    # that selected nothing.
    if "services" in payload:
        payload["services"] = normalize_services(payload["services"])
    if "image" not in payload and payload.get("image_name"):
        payload["image"] = payload["image_name"]
    return payload


def normalize_execution(execution: dict[str, Any] | None, *, keep_argv: bool) -> dict[str, Any]:
    execution = dict(execution or {})
    initiator = execution.get("initiator")
    if initiator:
        execution["initiator_arn"] = initiator
        execution["initiator"] = channel_initiator(
            short_initiator(initiator), execution.get("mode")
        )
    if not keep_argv:
        for key in _STRIPPED_EXECUTION_KEYS:
            execution.pop(key, None)
    return execution


def duration_ms(started_at: datetime | None, finished_at: datetime | None) -> int | None:
    if started_at is None or finished_at is None:
        return None
    return int((finished_at - started_at).total_seconds() * 1000)


def shown_cli_command(row: dict[str, Any]) -> str:
    """The command line an operation row shows.

    A stored line wins. `-c` is a Nix launch that kept only that token, so a
    k8s run is rebuilt from the payload. This is the line `command` matches.
    """
    execution = row.get("execution") or {}
    command = execution.get("cli_command") or ""
    if command and command != "-c":
        return command
    payload = row.get("payload") or {}
    kind = str(row.get("event_type") or "").split(".")[0]
    action = payload.get("action")
    environment = payload.get("environment")
    if kind != "deployment" or not action or not environment:
        return command or ""
    parts = [
        "inv k8s.arranger-app.do",
        "--action",
        str(action),
        "--environment",
        str(environment),
    ]
    services = payload.get("services")
    if isinstance(services, list):
        names = [str(item).strip() for item in services if str(item or "").strip()]
        if names:
            parts.extend(["--services", ",".join(names)])
    tag = payload.get("override_image_tag")
    if tag:
        parts.extend(["--override-image-tag", str(tag)])
    return " ".join(parts)


def lifecycle_row(row: dict[str, Any]) -> dict[str, Any]:
    """Assemble one operation row: latest event plus its start/finish span."""
    execution = normalize_execution(row["execution"], keep_argv=False)
    return {
        "operation_id": row["operation_id"],
        "event_type": row["event_type"],
        "status": row["status"],
        "occurred_at": row["occurred_at"],
        "started_at": row["started_at"],
        "finished_at": row["finished_at"],
        "duration_ms": duration_ms(row["started_at"], row["finished_at"]),
        "execution": execution,
        "payload": normalize_payload(row["payload"]),
        "invocation_id": execution.get("invocation_id"),
        "origin": origin_view(execution.get("origin")),
    }


def event_row(row: dict[str, Any]) -> dict[str, Any]:
    """One raw event for the operation detail panel."""
    return {
        "event_id": row["event_id"],
        "operation_id": row["operation_id"],
        "correlation_id": row["correlation_id"],
        "event_type": row["event_type"],
        "status": row["status"],
        "occurred_at": row["occurred_at"],
        "schema_version": row["schema_version"],
        "execution": normalize_execution(row["execution"], keep_argv=True),
        "payload": normalize_payload(row["payload"]),
        "inserted_at": row["inserted_at"],
    }


def origin_view(origin: dict[str, Any] | None) -> dict[str, Any] | None:
    """Who started a chain, as the UI shows it. `user_id` stays whole: it is the key."""
    if origin is None:
        return None
    return {
        "channel": origin["channel"],
        "user_id": origin["user_id"],
        "name": short_initiator(origin["name"]),
        "detail": origin["detail"],
    }


def trace_event_row(row: dict[str, Any]) -> dict[str, Any]:
    """One operation event of a chain: when, which process wrote it, who started it."""
    return {
        "event_id": row["event_id"],
        "operation_id": row["operation_id"],
        "event_type": row["event_type"],
        "status": row["status"],
        "occurred_at": row["occurred_at"],
        "invocation_id": row["invocation_id"],
        "parent": row["parent"],
        "origin": origin_view(row["origin"]),
    }


def invocation_row(row: dict[str, Any]) -> dict[str, Any]:
    """One CLI audit row: who ran which inv task, without access keys."""
    command = row.get("cli_command")
    if not command:
        argv = (row.get("execution") or {}).get("cli_argv")
        if isinstance(argv, list) and argv:
            command = " ".join(str(part) for part in argv)
        else:
            command = None
    return {
        "invocation_id": row["invocation_id"],
        "task_name": row["task_name"],
        "status": row["status"],
        "started_at": row["started_at"],
        "finished_at": row["finished_at"],
        "duration_ms": row["duration_ms"],
        "error": row["error"],
        "os_user": row["os_user"],
        "aws_profile": row["aws_profile"],
        "aws_caller": short_initiator(row.get("aws_caller_arn")),
        "cli_command": command,
        "tool": row.get("tool"),
        "ansible": row["ansible"],
        "operation_ids": list(row.get("operation_ids") or []),
        "trace_id": row["trace_id"],
        "parent": row["parent"],
        "origin": origin_view(row["origin"]),
    }


def drift_verdict(
    *,
    status: str,
    infra_drift: bool,
    pending_changes: bool,
    scan_status: str | None = None,
) -> str:
    """What the nightly scan found on one stack, in the words the UI colours.

    A scan that could not run says nothing about the stack, so it is `error`
    rather than clean; a stack whose finish has not arrived yet stays `running`.

    The scanner publishes its verdict, and where it did the verdict is taken
    rather than rebuilt: a reader that adds up two booleans has to guess what a
    third state would mean.
    """
    if status == "failed":
        return "error"
    if status != "succeeded":
        return status
    if scan_status:
        return scan_status
    return "drift" if infra_drift or pending_changes else "clean"


# The summary of a scan that has never run. The keys stay, so a reader tells
# "nothing scanned yet" from "everything clean" by `run_id` alone.
EMPTY_DRIFT_RUN = {
    "run_id": None,
    "started_at": None,
    "finished_at": None,
    "arranger_git_ref": None,
    "arranger_git_branch": None,
    "stacks_scanned": 0,
    "stacks_clean": 0,
    "stacks_drift": 0,
    "stacks_error": 0,
    "stacks_running": 0,
    "stacks_skipped": 0,
    "infra_drift_stacks": 0,
    "pending_changes_stacks": 0,
    "infra_drift_resources": 0,
    "pending_change_resources": 0,
}


def drift_run(row: dict[str, Any] | None) -> dict[str, Any]:
    if row is None:
        return dict(EMPTY_DRIFT_RUN)
    return {key: row[key] for key in EMPTY_DRIFT_RUN}


# One day of the drift history. `stacks_running` is deliberately not here: a
# run that is still going belongs on the live endpoint, and by the time a day is
# history the number is either zero or a job that died without a finish.
EMPTY_DRIFT_DAY = {
    "run_id": None,
    "stacks_scanned": 0,
    "stacks_clean": 0,
    "stacks_drift": 0,
    "stacks_error": 0,
    "stacks_skipped": 0,
    "infra_drift_stacks": 0,
    "pending_changes_stacks": 0,
    "infra_drift_resources": 0,
    "pending_change_resources": 0,
    # Arranger stamps these at the end of a fleet scan. Null means that night
    # has no snapshot yet — not a claim that nothing was still failing.
    "findings_terraform": None,
    "findings_kubernetes": None,
    "findings_tests": None,
}


def drift_days(rows: list[dict[str, Any]], *, days: int, tz: str) -> list[dict[str, Any]]:
    """One entry per calendar day of the window, oldest first, gaps included.

    A day the scan did not run answers with `run_id: null` and zeros rather than
    being left out: the missing night is the signal, and a chart that skips it
    draws a clean fleet nobody looked at.
    """
    by_day = {row["day"]: row for row in rows}
    today = datetime.now(ZoneInfo(tz)).date()
    out = []
    for day in (today - timedelta(days=offset) for offset in reversed(range(days))):
        body = _drift_day(by_day.get(day))
        body["findings_drift"] = (
            (body["stacks_drift"] or 0) + (body["stacks_error"] or 0) if body["run_id"] else 0
        )
        out.append({"day": day, **body})
    return out


def _drift_day(row: dict[str, Any] | None) -> dict[str, Any]:
    if row is None:
        return dict(EMPTY_DRIFT_DAY)
    return {key: row.get(key, default) for key, default in EMPTY_DRIFT_DAY.items()}


def drift_stack_row(row: dict[str, Any]) -> dict[str, Any]:
    """One stack of one scan run."""
    return {
        "tenant": row["tenant"],
        "stack": row["stack"],
        "operation_id": row["operation_id"],
        "status": row["status"],
        "drift_status": drift_verdict(
            status=row["status"],
            infra_drift=row["infra_drift"],
            pending_changes=row["pending_changes"],
            scan_status=row["scan_status"],
        ),
        "infra_drift": row["infra_drift"],
        "pending_changes": row["pending_changes"],
        "infra_drift_resources": row["infra_drift_resources"],
        "pending_change_resources": row["pending_change_resources"],
        "occurred_at": row["occurred_at"],
        # Milliseconds, like every other row this API returns; the scan payload
        # itself records seconds.
        "duration_ms": (
            None if row["duration_seconds"] is None else int(row["duration_seconds"] * 1000)
        ),
        "error_type": row["error_type"],
        # The type is the kind of failure; this is the failure. Without it every
        # errored stack on the board costs a manual re-run of the plan.
        "error": row["error"],
        # What the two counts above measured, resource by resource.
        "drifted_resources": row["drifted_resources"],
        "changed_resources": row["changed_resources"],
        # Set only on a skipped stack, and the whole point of reporting one:
        # "not scanned" without a reason reads as a bug in the scan.
        "skip_reason": row["skip_reason"],
        # The ref the stack itself was deployed from, against the ref the scan
        # planned with: the pair is what says "this stack runs older code".
        "deployed_git_ref": row["deployed_git_ref"],
    }


def latest_terminal(events: Iterable[dict[str, Any]]) -> dict[str, Any] | None:
    terminal = [event for event in events if event["status"] in TERMINAL_STATUSES]
    return terminal[-1] if terminal else None


def activity_key(kind: str, action: str | None) -> str:
    """`deployment` + `apply` -> `deployment.apply`; builds carry no action.

    Every manual action shares one series. The action stays available in the
    manual breakdown instead of creating one chart lane per command.
    """
    if kind == "manual":
        return "manual"
    return f"{kind}.{action}" if action else kind


# Actions that touch infrastructure. Everything else reads and reports.
CHANGE_ACTIONS = frozenset({"apply", "delete", "deploy", "destroy"})

# Worst first: a reader scanning the column sees the real damage before the noise.
_OUTCOME_ORDER = (
    "succeeded",
    "change_failed",
    "build_failed",
    "task_error",
    "manual_failed",
    "read_only_failed",
)

# Most consequential first, and the lane that never touched an environment last.
_SCOPE_ORDER = ("production", "staging", "other", "build")

def operation_scope(*, kind: str, tf_tier: str | None) -> str:
    """Which layer of the estate an operation touched.

    Production is read off the tenant's terraform tier rather than guessed from
    the name, because the tier is the place where the distinction is actually
    declared. A build gets its own lane: it produces an image and deploys it
    nowhere, so counting it as either layer inflates that layer.
    """
    if kind == "build":
        return "build"
    tier = (tf_tier or "").lower()
    if tier in ("prod", "production"):
        return "production"
    if tier in ("stage", "staging"):
        return "staging"
    return "other"


def operation_outcome(
    *,
    kind: str,
    action: str | None,
    status: str,
    failure_stage: str | None,
    kubectl_successful: bool | None,
) -> str:
    """Name a finished operation by how far it actually got.

    A single "failed" count hides three different events: an image that would
    not build, a change the infrastructure rejected, and a task that died on its
    own before touching anything. Only the middle one is a failed release.
    """
    if status != "failed":
        return status
    if kind == "manual":
        return "manual_failed"
    if kind == "build":
        return "build_failed"
    if action not in CHANGE_ACTIONS:
        return "read_only_failed"
    # kubectl reported back, so the cluster saw the manifests.
    if kubectl_successful is False:
        return "change_failed"
    if failure_stage:
        return "task_error"
    # Terraform: the CLI ran and exited non-zero.
    return "change_failed"


def outcome_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Grouped event counts -> one row per series, outcome and layer."""
    counted: dict[tuple[str, str, str], int] = {}
    for row in rows:
        series = activity_key(row["kind"], row["action"])
        outcome = operation_outcome(
            kind=row["kind"],
            action=row["action"],
            status=row["status"],
            failure_stage=row["failure_stage"],
            kubectl_successful=row["kubectl_successful"],
        )
        key = (series, operation_scope(kind=row["kind"], tf_tier=row["tf_tier"]), outcome)
        counted[key] = counted.get(key, 0) + row["operations"]
    return [
        {"series": series, "outcome": outcome, "scope": scope, "operations": operations}
        for (series, scope, outcome), operations in sorted(
            counted.items(),
            key=lambda item: (
                item[0][0],
                _SCOPE_ORDER.index(item[0][1]),
                _OUTCOME_ORDER.index(item[0][2]),
            ),
        )
    ]


def environment_breakdown(
    rows: list[dict[str, Any]], *, limit: int
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """The busiest environments, plus one row accounting for the rest.

    A table of the top fifteen is readable; a table of every environment is not.
    But cutting the tail silently means the column adds up to less than the
    window really held, so what was cut is returned with it.
    """
    rest = rows[limit:]
    other = {
        "environments": len(rest),
        "operations": sum(row["operations"] for row in rest),
        "succeeded": sum(row["succeeded"] for row in rest),
        "failed": sum(row["failed"] for row in rest),
    }
    return rows[:limit], other


def quality_days(rows: list[dict[str, Any]], *, days: int, tz: str) -> list[dict[str, Any]]:
    """One entry per calendar day: how each layer's operations ended that day."""
    grouped: dict[Any, dict[str, dict[str, int]]] = {}
    for row in rows:
        scope = operation_scope(kind=row["kind"], tf_tier=row["tf_tier"])
        outcome = operation_outcome(
            kind=row["kind"],
            action=row["action"],
            status=row["status"],
            failure_stage=row["failure_stage"],
            kubectl_successful=row["kubectl_successful"],
        )
        outcomes = grouped.setdefault(row["day"], {}).setdefault(scope, {})
        outcomes[outcome] = outcomes.get(outcome, 0) + row["operations"]

    today = datetime.now(ZoneInfo(tz)).date()
    return [
        {"day": day, "scopes": grouped.get(day, {})}
        for day in (today - timedelta(days=offset) for offset in reversed(range(days)))
    ]


def duration_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Percentiles in milliseconds, the unit every other duration uses."""
    return [
        {
            "series": activity_key(row["kind"], row["action"]),
            "operations": row["operations"],
            "p50_ms": _milliseconds(row["p50_seconds"]),
            "p90_ms": _milliseconds(row["p90_seconds"]),
            "max_ms": _milliseconds(row["max_seconds"]),
        }
        for row in rows
    ]


def _milliseconds(seconds: Any) -> int | None:
    return None if seconds is None else int(float(seconds) * 1000)


def _actor(row: dict[str, Any]) -> tuple[str | None, str]:
    """(user_id, name) a row counts for.

    A run that carries its chain origin is that user, whatever spelling its
    initiator had. A run from before tracing keeps the name it always had and
    no user_id.
    """
    user_id = row["origin_user_id"]
    if user_id:
        return user_id, short_initiator(row["origin_name"]) or user_id
    return None, _stand_initiator(row["initiator"], row["mode"])


def initiator_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Who ran it, with every spelling of the same actor merged into one row.

    A missing name stays an empty string so the UI can show an Unknown row and
    still add up to the Changes tile.
    """
    merged: dict[tuple[str | None, str], dict[str, Any]] = {}
    for row in rows:
        user_id, name = _actor(row)
        entry = merged.setdefault(
            (user_id, "" if user_id else name),
            {
                "initiator": name,
                "user_id": user_id,
                "automated": False,
                "operations": 0,
                "failed": 0,
            },
        )
        entry["automated"] = entry["automated"] or row["mode"] == "codebuild"
        entry["operations"] += row["operations"]
        entry["failed"] += row["failed"]
    return sorted(
        merged.values(),
        key=lambda entry: (-entry["operations"], entry["initiator"] or "\uffff"),
    )


def user_channel(name: str) -> str:
    """How this name reaches the system: a laptop, Slack, or a pipeline."""
    lowered = name.lower()
    if lowered.startswith("slack:"):
        return "slack"
    if lowered.startswith("local:"):
        return "local"
    if lowered in _PIPELINE_INITIATORS:
        return "pipeline"
    return "other"


def user_rows(
    *,
    operations: list[dict[str, Any]],
    runs: list[dict[str, Any]],
    manual: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Everyone who ran something, one entry per name a journal row shows in **by**.

    The same `short_initiator` and `channel_initiator` rules as Statistics Who
    merge every spelling of one actor. A Slack and a laptop run stay two entries:
    nothing says `slack:dave` and `dave` are one person. An audit row has no mode,
    so it reads as a laptop run, with the OS user when STS was not reached. A
    name that is blank is not a user.
    """
    merged: dict[str, dict[str, Any]] = {}

    def add(
        name: str,
        *,
        operations: int = 0,
        failed: int = 0,
        runs: int = 0,
        row: dict,
        channel: str | None = None,
    ) -> None:
        name = name.strip()
        if not name:
            return
        entry = merged.setdefault(
            name,
            {
                "name": name,
                "channel": channel or user_channel(name),
                "operations": 0,
                "failed": 0,
                "runs": 0,
                "first_at": None,
                "last_at": None,
            },
        )
        entry["operations"] += operations
        entry["failed"] += failed
        entry["runs"] += runs
        first, last = row.get("first_at"), row.get("last_at")
        if first is not None and (entry["first_at"] is None or first < entry["first_at"]):
            entry["first_at"] = first
        if last is not None and (entry["last_at"] is None or last > entry["last_at"]):
            entry["last_at"] = last

    for row in operations:
        if row["origin_name"]:
            add(
                short_initiator(row["origin_name"]) or "",
                operations=row["operations"],
                failed=row["failed"],
                row=row,
                channel=_ORIGIN_CHANNEL[row["origin_channel"]],
            )
            continue
        name = channel_initiator(short_initiator(row["initiator"]), row["mode"]) or ""
        add(name, operations=row["operations"], failed=row["failed"], row=row)
    for row in manual:
        name = channel_initiator(short_initiator(row["actor"]), None) or ""
        add(name, operations=row["closed"], row=row)
    for row in runs:
        caller = row.get("aws_caller_arn")
        who = short_initiator(caller) if caller else (row.get("os_user") or "")
        add(channel_initiator(who, "local") or "", runs=row["runs"], row=row)

    return sorted(merged.values(), key=lambda entry: (entry["name"].casefold(), entry["name"]))


def activity_series(rows: list[dict[str, Any]], *, days: int, tz: str) -> list[dict[str, Any]]:
    """Turn grouped counts into one entry per calendar day, gaps included.

    A chart needs the quiet days as much as the busy ones, and the database only
    returns days that saw an event.
    """
    grouped: dict[Any, dict[str, dict[str, int]]] = {}
    for row in rows:
        key = activity_key(row["kind"], row["action"])
        series = grouped.setdefault(row["day"], {})
        counts = series.setdefault(key, {"succeeded": 0, "failed": 0, "operations": 0})
        counts.setdefault(row["status"], 0)
        counts[row["status"]] += row["operations"]
        counts["operations"] += row["operations"]

    today = datetime.now(ZoneInfo(tz)).date()
    return [
        {"day": day, "series": grouped[day] if day in grouped else {}}
        for day in (today - timedelta(days=offset) for offset in reversed(range(days)))
    ]


# Disposable stands. The ttl rule is the one arranger applies in
# `stand.up --take-vacant` and the vacant badge draws: the `ttl` label when it is
# an integer 1-30, else the cluster default.
STAND_MIN_TTL_DAYS = 1
STAND_MAX_TTL_DAYS = 30
STAND_DEFAULT_OWNER = "devops"

# Upper bound in hours, `None` for the open-ended last bucket.
STAND_SESSION_BUCKETS = (("<1h", 1), ("<1d", 24), ("1-3d", 72), ("3-7d", 168), (">7d", None))


def stand_ttl_days(labels: dict[str, Any] | None, *, default: int) -> int:
    ttl = (labels or {}).get("ttl")
    if isinstance(ttl, bool) or not isinstance(ttl, int):
        return default
    if not STAND_MIN_TTL_DAYS <= ttl <= STAND_MAX_TTL_DAYS:
        return default
    return ttl


def stand_taken_at(labels: dict[str, Any] | None) -> datetime | None:
    """The claim `stand.up` wrote; a malformed label is no claim."""
    value = (labels or {}).get("taken_at")
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def stand_state(
    *,
    last_action: str | None,
    last_status: str | None,
    idle_days: int | None,
    ttl_days: int,
    claimed: bool = False,
) -> str:
    """`never`, `free`, `claimed`, `active` or `expired`.

    Only a successful delete says the namespace is empty; an apply of any outcome
    or a failed delete leaves the stand up, and up past its ttl is what the reaper
    tears down. `claimed` is a down stand whose newest touch is a live claim:
    somebody's `stand.up` is on its way and `--take-vacant` passes it by.
    """
    down = last_action is None or (last_action == "delete" and last_status == "succeeded")
    if down and claimed:
        return "claimed"
    if last_action is None:
        return "never"
    if down:
        return "free"
    return "expired" if idle_days is not None and idle_days >= ttl_days else "active"


def _stand_initiator(initiator: str | None, mode: str | None) -> str:
    return (channel_initiator(short_initiator(initiator), mode) or "").strip()


def stand_rows(
    rows: list[dict[str, Any]],
    *,
    sessions: list[dict[str, Any]],
    default_ttl_days: int,
    window_start: datetime,
    now: datetime,
) -> list[dict[str, Any]]:
    """One row per configured stand, in configured order, with the journal's verdict."""
    sessions_started: dict[str, int] = {}
    for session in sessions:
        if session["started_at"] >= window_start:
            sessions_started[session["environment"]] = (
                sessions_started.get(session["environment"], 0) + 1
            )
    stands = []
    for row in rows:
        labels = row["labels"] or {}
        ttl_days = stand_ttl_days(labels, default=default_ttl_days)
        last_at = row["last_occurred_at"]
        # The clock is the newer of the last apply/delete and the claim
        # (`taken_at`), the rule arranger's `stand.up --take-vacant` applies.
        taken = stand_taken_at(labels)
        touches = [t for t in (last_at, taken) if t is not None]
        idle_days = None if not touches else (now - max(touches)).days
        claim_is_newest = taken is not None and (last_at is None or taken > last_at)
        state = stand_state(
            last_action=row["last_action"],
            last_status=row["last_status"],
            idle_days=idle_days,
            ttl_days=ttl_days,
            claimed=claim_is_newest and idle_days < ttl_days,
        )
        last = None
        if row["last_action"] is not None:
            last = {
                "action": row["last_action"],
                "status": row["last_status"],
                "occurred_at": last_at,
                "operation_id": row["last_operation_id"],
                "initiator": _stand_initiator(row["last_initiator"], row["last_mode"]),
            }
        stands.append(
            {
                "environment": row["environment"],
                "owner": labels.get("owned_by") or STAND_DEFAULT_OWNER,
                "ttl_days": ttl_days,
                "state": state,
                "up": state in ("active", "expired"),
                "idle_days": idle_days,
                "taken_at": taken,
                "taken_by": labels.get("taken_by"),
                "last": last,
                "operations": row["operations"],
                "sessions": sessions_started.get(row["environment"], 0),
            }
        )
    return stands


def stand_summary(stands: list[dict[str, Any]]) -> dict[str, int]:
    return {
        "stands": len(stands),
        "up": sum(1 for stand in stands if stand["up"]),
        "active": sum(1 for stand in stands if stand["state"] == "active"),
        "expired": sum(1 for stand in stands if stand["state"] == "expired"),
        "free": sum(1 for stand in stands if stand["state"] == "free"),
        "never_used": sum(1 for stand in stands if stand["state"] == "never"),
        "claimed": sum(1 for stand in stands if stand["state"] == "claimed"),
    }


def _calendar_days(*, days: int, tz: str) -> list[Any]:
    today = datetime.now(ZoneInfo(tz)).date()
    return [today - timedelta(days=offset) for offset in reversed(range(days))]


def stand_days(
    daily_operations: list[dict[str, Any]],
    daily_tasks: list[dict[str, Any]],
    *,
    sessions: list[dict[str, Any]],
    days: int,
    tz: str,
) -> list[dict[str, Any]]:
    """One entry per calendar day: operations and tasks by status, stands up at day end."""
    operations: dict[Any, dict[str, dict[str, int]]] = {}
    for row in daily_operations:
        by_action = operations.setdefault(row["day"], {})
        counts = by_action.setdefault(row["action"], {"succeeded": 0, "failed": 0})
        counts[row["status"]] = counts.get(row["status"], 0) + row["operations"]
    tasks: dict[Any, dict[str, dict[str, int]]] = {}
    for row in daily_tasks:
        by_task = tasks.setdefault(row["day"], {})
        counts = by_task.setdefault(row["task_name"], {"succeeded": 0, "failed": 0})
        counts[row["status"]] = counts.get(row["status"], 0) + row["runs"]

    zone = ZoneInfo(tz)
    result = []
    for day in _calendar_days(days=days, tz=tz):
        day_end = datetime.combine(day + timedelta(days=1), datetime.min.time(), tzinfo=zone)
        up = sum(
            1
            for session in sessions
            if session["started_at"] < day_end
            and (session["ended_at"] is None or session["ended_at"] >= day_end)
        )
        result.append(
            {
                "day": day,
                "operations": operations.get(day, {}),
                "tasks": tasks.get(day, {}),
                "up": up,
            }
        )
    return result


def _percentile(values: list[float], fraction: float) -> float | None:
    """`percentile_cont`: linear interpolation between the two nearest ranks."""
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * fraction
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)


def stand_session_stats(
    sessions: list[dict[str, Any]], *, window_start: datetime
) -> dict[str, Any]:
    """Sessions that opened in the window: how many closed, how long they lived."""
    opened = [session for session in sessions if session["started_at"] >= window_start]
    closed = [session for session in opened if session["ended_at"] is not None]
    hours = [
        (session["ended_at"] - session["started_at"]).total_seconds() / 3600 for session in closed
    ]
    buckets = []
    for label, upper in STAND_SESSION_BUCKETS:
        lower = buckets[-1]["upper_hours"] if buckets else 0
        count = sum(1 for h in hours if h >= lower and (upper is None or h < upper))
        buckets.append({"bucket": label, "sessions": count, "upper_hours": upper})
    for bucket in buckets:
        del bucket["upper_hours"]
    p50 = _percentile(hours, 0.5)
    p90 = _percentile(hours, 0.9)
    return {
        "opened": len(opened),
        "closed": len(closed),
        "open": len(opened) - len(closed),
        "p50_hours": None if p50 is None else round(p50, 1),
        "p90_hours": None if p90 is None else round(p90, 1),
        "buckets": buckets,
    }


def stand_initiator_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Who worked on stands, every spelling of one actor merged, with their stand count."""
    merged: dict[tuple[str | None, str], dict[str, Any]] = {}
    for row in rows:
        user_id, name = _actor(row)
        entry = merged.setdefault(
            (user_id, "" if user_id else name),
            {
                "initiator": name,
                "user_id": user_id,
                "automated": False,
                "operations": 0,
                "failed": 0,
                "stands": set(),
                "last_at": None,
            },
        )
        entry["automated"] = entry["automated"] or row["mode"] == "codebuild"
        entry["operations"] += row["operations"]
        entry["failed"] += row["failed"]
        entry["stands"].add(row["environment"])
        if entry["last_at"] is None or row["last_at"] > entry["last_at"]:
            entry["last_at"] = row["last_at"]
    result = []
    for entry in merged.values():
        entry["stands"] = len(entry["stands"])
        result.append(entry)
    return sorted(result, key=lambda entry: (-entry["operations"], entry["initiator"] or "\uffff"))


def stand_task_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "task": row["task_name"],
            "runs": row["runs"],
            "succeeded": row["succeeded"],
            "failed": row["failed"],
            "p50_ms": None if row["p50_ms"] is None else int(row["p50_ms"]),
            "p90_ms": None if row["p90_ms"] is None else int(row["p90_ms"]),
            "max_ms": None if row["max_ms"] is None else int(row["max_ms"]),
        }
        for row in rows
    ]


def stand_failure_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Failed stand deploys named the way `/stats/quality` names them."""
    merged: dict[tuple[str, str | None], int] = {}
    for row in rows:
        outcome = operation_outcome(
            kind="deployment",
            action=row["action"],
            status="failed",
            failure_stage=row["failure_stage"],
            kubectl_successful=row["kubectl_successful"],
        )
        key = (outcome, row["failure_stage"])
        merged[key] = merged.get(key, 0) + row["operations"]
    return [
        {"outcome": outcome, "stage": stage, "operations": operations}
        for (outcome, stage), operations in sorted(
            merged.items(), key=lambda item: (-item[1], item[0][0], item[0][1] or "")
        )
    ]


def stands_report(
    *,
    states: list[dict[str, Any]],
    sessions: list[dict[str, Any]],
    daily_operations: list[dict[str, Any]],
    daily_tasks: list[dict[str, Any]],
    initiators: list[dict[str, Any]],
    tasks: list[dict[str, Any]],
    failures: list[dict[str, Any]],
    reclaims: list[dict[str, Any]],
    days: int,
    tz: str,
    default_ttl_days: int,
    now: datetime | None = None,
) -> dict[str, Any]:
    now = now or datetime.now(ZoneInfo(tz))
    window_start = datetime.combine(
        _calendar_days(days=days, tz=tz)[0], datetime.min.time(), tzinfo=ZoneInfo(tz)
    )
    stands = stand_rows(
        states,
        sessions=sessions,
        default_ttl_days=default_ttl_days,
        window_start=window_start,
        now=now,
    )
    return {
        "window_days": days,
        "timezone": tz,
        "ttl_days": default_ttl_days,
        "summary": stand_summary(stands),
        "stands": stands,
        "days": stand_days(daily_operations, daily_tasks, sessions=sessions, days=days, tz=tz),
        "sessions": stand_session_stats(sessions, window_start=window_start),
        "initiators": stand_initiator_rows(initiators),
        "tasks": stand_task_rows(tasks),
        "failures": stand_failure_rows(failures),
        "reclaims": {row["reason"]: row["operations"] for row in reclaims},
    }


# Distance from the previous release semver of the same image. A patch bump is
# the only signal the tag carries; it is not a verdict that the change fixed a
# broken release. A version that did not move, or moved backwards, is a rebuild.
_BUMP_ORDER = ("major", "minor", "patch", "first", "rebuild")
_DEPLOY_SCOPES = ("production", "staging", "other")
_RECENT_RELEASES = 15
TEST_LOOKBACK_HOURS = 24


def version_bump(
    *,
    major: int,
    minor: int,
    patch: int,
    prev_major: int | None,
    prev_minor: int | None,
    prev_patch: int | None,
) -> str:
    """How this release semver moved relative to the previous one of that image."""
    if prev_major is None:
        return "first"
    current = (major, minor, patch)
    previous = (prev_major, prev_minor, prev_patch)
    if current == previous:
        return "rebuild"
    if major > prev_major:
        return "major"
    if major == prev_major and minor > prev_minor:
        return "minor"
    if major == prev_major and minor == prev_minor and patch > prev_patch:
        return "patch"
    return "rebuild"


def _empty_bumps() -> dict[str, int]:
    return {name: 0 for name in _BUMP_ORDER}


def _empty_deploy() -> dict[str, int]:
    return {"applies": 0, "versioned": 0, "tested": 0, "tested_red": 0, "untested": 0}


def delivery_report(
    *,
    builds: list[dict[str, Any]],
    deploys: list[dict[str, Any]],
    tests: list[dict[str, Any]],
    service_count: int | None,
    days: int,
    tz: str,
) -> dict[str, Any]:
    """Release versions, applies by layer, and whether a test ran before them.

    `tested` is the last `test.finished` for that environment in the
    `TEST_LOOKBACK_HOURS` before the apply. A quiet day is still present, with
    zeros, so a chart of untested production applies does not skip the days
    nothing shipped.
    """
    versions = _empty_bumps()
    bumps_by_day: dict[Any, dict[str, int]] = {}
    recent: list[dict[str, Any]] = []
    for row in builds:
        bump = version_bump(
            major=row["major"],
            minor=row["minor"],
            patch=row["patch"],
            prev_major=row["prev_major"],
            prev_minor=row["prev_minor"],
            prev_patch=row["prev_patch"],
        )
        versions[bump] += 1
        day_bumps = bumps_by_day.setdefault(row["day"], _empty_bumps())
        day_bumps[bump] += 1
        recent.append(
            {
                "image": row["image"],
                "version": row["version"],
                "bump": bump,
                "occurred_at": row["occurred_at"],
            }
        )
    recent.sort(key=lambda item: item["occurred_at"], reverse=True)

    totals = {scope: _empty_deploy() for scope in _DEPLOY_SCOPES}
    deploys_by_day: dict[Any, dict[str, dict[str, int]]] = {}
    for row in deploys:
        scope = row["scope"] if row["scope"] in totals else "other"
        bucket = totals[scope]
        day_bucket = deploys_by_day.setdefault(row["day"], {})
        day_scope = day_bucket.setdefault(scope, _empty_deploy())
        for field in bucket:
            bucket[field] += row[field]
            day_scope[field] += row[field]

    test_runs = {"succeeded": 0, "failed": 0}
    for row in tests:
        if row["status"] in test_runs:
            test_runs[row["status"]] = row["runs"]

    return {
        "window_days": days,
        "timezone": tz,
        "test_lookback_hours": TEST_LOOKBACK_HOURS,
        "service_count": service_count,
        "versions": versions,
        "deploys": [{"scope": scope, **totals[scope]} for scope in _DEPLOY_SCOPES],
        "tests": test_runs,
        "days": [
            {
                "day": day,
                "bumps": bumps_by_day.get(day, _empty_bumps()),
                "deploys": {
                    scope: deploys_by_day.get(day, {}).get(scope, _empty_deploy())
                    for scope in _DEPLOY_SCOPES
                },
            }
            for day in _calendar_days(days=days, tz=tz)
        ],
        "recent": recent[:_RECENT_RELEASES],
    }
