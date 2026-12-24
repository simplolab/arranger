"""Operation tracing: who started a chain of ARRANGER processes.

A process that starts another one hands the chain over in `ARRANGER_TRACE`.
This module is the only reader and builder of that value. See
`doc/user-guide/explanation/operation-tracing.md`.
"""

from __future__ import annotations

import json
import re
from typing import Any, Mapping

TRACE_ENV = "ARRANGER_TRACE"
SLACK_METADATA_ENV = "SLACK_BOT_METADATA"
TRUSTED_RUNNER_ENV = "CODEBUILD_BUILD_ID"

ORIGIN_CHANNELS = (
    "api",
    "codebuild",
    "gitlab",
    "local",
    "operator",
    "schedule",
    "slack",
)

_SLACK_NAME_RE = re.compile(r"^[A-Za-z0-9._-]+$")
_SLACK_USER_ID_RE = re.compile(r"^[UW][A-Z0-9]+$")
_SLACK_CHANNEL_ID_RE = re.compile(r"^[CDG][A-Z0-9]+$")
_SLACK_NOT_A_PERSON = frozenset({"unknown", "none"})


def make_origin(
    channel: str,
    *,
    user_id: str | None = None,
    name: str | None = None,
    detail: dict[str, str] | None = None,
) -> dict[str, Any]:
    if channel not in ORIGIN_CHANNELS:
        raise ValueError(
            f">> Unknown origin channel {channel!r}. Allowed: {', '.join(ORIGIN_CHANNELS)}."
        )
    return {
        "channel": channel,
        "user_id": user_id,
        "name": name,
        "detail": detail or {},
    }


def _metadata_fields(raw: str | None) -> dict[str, str]:
    if not raw:
        return {}
    cleaned = raw.strip().strip("'").replace('"', "")
    normalized = cleaned.replace("\r\n", "\n").replace("\\n", "\n")
    fields = {}
    for line in normalized.split("\n"):
        if ": " not in line:
            continue
        key, value = line.split(": ", 1)
        fields[key.strip().upper()] = value.strip()
    return fields


def _valid(fields: dict[str, str], key: str, pattern: re.Pattern) -> str | None:
    value = fields[key] if key in fields else None
    if not value or not pattern.fullmatch(value):
        return None
    return value


def slack_origin(raw: str | None) -> dict[str, Any] | None:
    """The Slack person in `SLACK_BOT_METADATA`, or None when there is none.

    Malformed metadata counts as absent so a tracked operation still records.
    """

    fields = _metadata_fields(raw)
    name = _valid(fields, "USER_NAME", _SLACK_NAME_RE)
    if name is not None and name.lower() in _SLACK_NOT_A_PERSON:
        name = None
    user_id = _valid(fields, "USER_ID", _SLACK_USER_ID_RE)
    if name is None and user_id is None:
        return None
    detail = {}
    channel_id = _valid(fields, "CHANNEL_ID", _SLACK_CHANNEL_ID_RE)
    if channel_id is not None:
        detail["channel_id"] = channel_id
    channel_name = _valid(fields, "CHANNEL_NAME", _SLACK_NAME_RE)
    if channel_name is not None:
        detail["channel_name"] = channel_name
    return make_origin("slack", user_id=user_id, name=name, detail=detail)


def trusted_runner(environ: Mapping[str, str]) -> bool:
    return bool(environ.get(TRUSTED_RUNNER_ENV))


def root_origin(*, environ: Mapping[str, str], initiator: str | None) -> dict[str, Any]:
    """Origin of a process that has no inherited trace."""

    if trusted_runner(environ):
        slack = slack_origin(environ.get(SLACK_METADATA_ENV))
        if slack is not None:
            return slack
        return make_origin("codebuild", name=initiator)
    user_id = initiator if initiator and initiator.startswith("arn:") else None
    return make_origin("local", user_id=user_id, name=initiator)


def encode_trace(
    *,
    trace_id: str | None,
    origin: dict[str, Any],
    parent: dict[str, str] | None = None,
) -> str:
    if not trace_id:
        raise ValueError(">> A trace needs a trace_id.")
    return json.dumps(
        {"trace_id": trace_id, "parent": parent, "origin": origin}, sort_keys=True
    )


def _optional_text(value: Any) -> str | None:
    if value is not None and not isinstance(value, str):
        raise TypeError("expected text")
    return value


def _decode_trace(raw: str) -> dict[str, Any]:
    payload = json.loads(raw)
    trace_id = payload["trace_id"]
    if not isinstance(trace_id, str) or not trace_id:
        raise ValueError("trace_id must be a non-empty string")
    source = payload["origin"]
    detail = source["detail"]
    if not isinstance(detail, dict):
        raise TypeError("detail must be an object")
    origin = make_origin(
        source["channel"],
        user_id=_optional_text(source["user_id"]),
        name=_optional_text(source["name"]),
        detail=detail,
    )
    parent = payload["parent"]
    if parent is not None:
        parent = {"kind": parent["kind"], "id": parent["id"]}
        if not all(isinstance(value, str) and value for value in parent.values()):
            raise ValueError("parent needs a kind and an id")
    return {"trace_id": trace_id, "parent": parent, "origin": origin}


def inherited_trace(environ: Mapping[str, str]) -> dict[str, Any] | None:
    """The chain handed over by the parent process, or None.

    Honoured only on a trusted runner. A malformed value is ignored: tracing
    must never break the task it describes.
    """

    raw = environ.get(TRACE_ENV)
    if not raw or not trusted_runner(environ):
        return None
    try:
        return _decode_trace(raw)
    except (ValueError, TypeError, KeyError):
        return None


def resolve_trace(
    *,
    environ: Mapping[str, str],
    invocation_id: str | None,
    root: dict[str, Any],
) -> dict[str, Any]:
    """Trace fields for the current process: inherited, else a new root chain."""

    inherited = inherited_trace(environ)
    if inherited is not None:
        return inherited
    return {"trace_id": invocation_id, "parent": None, "origin": root}


def child_environment(*, trace: dict[str, Any], invocation_id: str) -> dict[str, str]:
    """Environment entry that makes the current process the parent of the next."""

    return {
        TRACE_ENV: encode_trace(
            trace_id=trace["trace_id"],
            origin=trace["origin"],
            parent={"kind": "invocation", "id": invocation_id},
        )
    }
