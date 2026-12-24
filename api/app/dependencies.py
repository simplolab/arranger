"""Shared FastAPI dependencies."""

from __future__ import annotations

from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from typing import Any

from fastapi import Depends, HTTPException, Query, Request

from .config import Settings
from .control_plane import ControlPlaneReader
from .repository import MetadataRepository

VALID_STATUSES = ("running", "succeeded", "failed")
VALID_INVOCATION_STATUSES = ("succeeded", "failed")
# The event families, spelled as the event type spells them.
VALID_KINDS = ("build", "deployment", "terraform", "test", "manual", "ansible", "tool")
VALID_SCOPES = ("mutating", "diff")
DEFAULT_OPERATIONS_DAYS = 30


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_repository(request: Request) -> MetadataRepository:
    return request.app.state.repository


def get_k8s_state_store(request: Request) -> Any:
    return request.app.state.k8s_state_store


def get_control_plane_reader(request: Request) -> ControlPlaneReader:
    reader = request.app.state.control_plane_reader
    if reader is None:
        raise HTTPException(
            status_code=501,
            detail="Control-plane monitoring is not configured",
        )
    return reader


def get_limit(
    limit: int | None = Query(default=None, ge=1),
    settings: Settings = Depends(get_settings),
) -> int:
    if limit is None:
        return settings.default_limit
    return min(limit, settings.max_limit)


def get_timezone(
    tz: str | None = Query(default=None),
    settings: Settings = Depends(get_settings),
) -> str:
    """Day buckets depend on the viewer's timezone, so it travels as a parameter."""
    name = tz or settings.display_timezone
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        raise HTTPException(status_code=422, detail=f"unknown timezone '{name}'")
    return name


def _csv_allowed(value: str | None, allowed: tuple[str, ...], *, name: str) -> str | None:
    """One token, or several joined by commas. Unknown tokens are 422."""
    if value is None or value == "all":
        return None
    parts = [part.strip() for part in value.split(",") if part.strip()]
    chosen: list[str] = []
    for part in parts:
        if part == "all":
            continue
        if part not in allowed:
            raise HTTPException(
                status_code=422,
                detail=f"{name} must be one of {', '.join(allowed)} or 'all'",
            )
        if part not in chosen:
            chosen.append(part)
    if not chosen or set(chosen) == set(allowed):
        return None
    return ",".join(chosen)


def get_status(status: str | None = Query(default=None)) -> str | None:
    return _csv_allowed(status, VALID_STATUSES, name="status")


def get_invocation_status(status: str | None = Query(default=None)) -> str | None:
    if status is None or status == "all":
        return None
    if status not in VALID_INVOCATION_STATUSES:
        raise HTTPException(
            status_code=422,
            detail=f"status must be one of {', '.join(VALID_INVOCATION_STATUSES)} or 'all'",
        )
    return status


def get_kind(kind: str | None = Query(default=None)) -> str | None:
    return _csv_allowed(kind, VALID_KINDS, name="kind")


def get_changed(changed: str | None = Query(default=None)) -> bool | None:
    """Apply outcome. Omitted is every run. A row without the field matches neither."""
    if changed is None or changed == "":
        return None
    if changed == "true":
        return True
    if changed == "false":
        return False
    raise HTTPException(status_code=422, detail="changed must be true or false")


def get_scope(scope: str | None = Query(default=None)) -> str | None:
    """Statistics Failed is mutating work; unsuccessful diffs are a separate count."""
    if scope is None or scope == "":
        return None
    if scope not in VALID_SCOPES:
        raise HTTPException(
            status_code=422,
            detail=f"scope must be one of {', '.join(VALID_SCOPES)}",
        )
    return scope


def get_audit_days(days: str | None = Query(default=None)) -> int | None:
    """Lookback for the audit log. Omitted or `all` is the whole trail."""
    if days is None or days == "" or days == "all":
        return None
    try:
        value = int(days)
    except ValueError:
        value = 0
    if value < 1:
        raise HTTPException(status_code=422, detail="days must be a positive integer or 'all'")
    return value


def get_command(command: str | None = Query(default=None)) -> str | None:
    """A substring of the command line the row shows. Blank means no filter."""
    if command is None:
        return None
    text = command.strip()
    if not text:
        return None
    if len(text) > 200:
        raise HTTPException(status_code=422, detail="command filter is too long")
    return text


def get_by(by: str | None = Query(default=None)) -> str | None:
    """One name as a journal row shows it in **by**. Blank means no filter."""
    if by is None:
        return None
    name = by.strip()
    if not name:
        return None
    if len(name) > 200:
        raise HTTPException(status_code=422, detail="by filter is too long")
    return name


def get_operations_days(days: str | None = Query(default=None)) -> int | None:
    """Lookback in days. `None` is unbounded. Omitting the param is 30 days."""
    if days is None:
        return DEFAULT_OPERATIONS_DAYS
    if days == "all":
        return None
    try:
        value = int(days)
    except ValueError:
        value = 0
    if value < 1:
        raise HTTPException(
            status_code=422,
            detail="days must be a positive integer or 'all'",
        )
    return value
