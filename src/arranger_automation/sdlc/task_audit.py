"""Register Invoke tasks with the shared invocation audit."""

from __future__ import annotations

import contextvars
from datetime import datetime, timezone
import functools
import json
import os
from typing import Any, Callable
import uuid
import warnings

from invoke import Collection, Task

from arranger_globals import to_kebab
from arranger_metadata.store import connect, query
from .invocation import (
    bind_current_invocation_id,
    current_invocation_id,
    execution_context,
    reset_current_invocation_id,
)

_AUDIT_DEPTH: contextvars.ContextVar[int] = contextvars.ContextVar(
    "arranger_task_audit_depth",
    default=0,
)

# Extra fields a task wants stored on its audit row (playbook, mode, secret
# name). Never put secret material here. Reset when the audited task returns
# so a later task in the same process does not inherit it.
_EXECUTION_EXTRAS: contextvars.ContextVar[dict[str, Any] | None] = (
    contextvars.ContextVar(
        "arranger_task_audit_execution_extras",
        default=None,
    )
)


def contribute_execution_context(extra: dict[str, Any]) -> None:
    """Merge ``extra`` into the audit row of the task currently running."""

    if current_invocation_id() is None:
        return
    current = _EXECUTION_EXTRAS.get()
    merged = {} if current is None else dict(current)
    merged.update(extra)
    _EXECUTION_EXTRAS.set(merged)


def audit_enabled() -> bool:
    raw = os.getenv("ARRANGER_TASK_AUDIT", "").strip().lower()
    return bool(os.getenv("ARRANGER_METADATA_WRITER_URL")) and raw not in {
        "0",
        "false",
        "no",
        "off",
    }


def record_task_invocation(
    *,
    task_name: str,
    status: str,
    started_at: datetime,
    finished_at: datetime,
    error: str | None,
    invocation_id: str,
) -> None:
    if not audit_enabled():
        return
    execution = execution_context(task_name, invocation_id)
    execution.update(_EXECUTION_EXTRAS.get() or {})
    execution.update(invocation_id=invocation_id)
    duration_ms = max(0, int((finished_at - started_at).total_seconds() * 1000))
    try:
        with connect() as connection, connection.cursor() as cursor:
            cursor.execute(
                query("insert_task_invocation"),
                (
                    invocation_id,
                    task_name,
                    status,
                    started_at,
                    finished_at,
                    duration_ms,
                    error,
                    execution["initiator"],
                    None,
                    None,
                    None,
                    None,
                    None,
                    json.dumps(execution),
                ),
            )
    except Exception as exc:
        warnings.warn(
            f"Could not record task invocation {invocation_id} ({type(exc).__name__}).",
            stacklevel=2,
        )


def wrap_task_for_audit(task: Task, *, qualified_name: str) -> Task:
    """Return the task with an audit wrapper around its body, or unchanged."""

    if getattr(task, "_arranger_task_audit_wrapped", False):
        return task

    original: Callable[..., Any] = task.body

    @functools.wraps(original)
    def body(*args, **kwargs):
        skip_dry_run = (
            getattr(task, "_arranger_task_audit_skip_dry_run", False)
            and "dry_run" in kwargs
            and kwargs["dry_run"]
        )
        if not audit_enabled() or _AUDIT_DEPTH.get() > 0 or skip_dry_run:
            return original(*args, **kwargs)
        invocation_id = uuid.uuid4().hex
        depth_token = _AUDIT_DEPTH.set(_AUDIT_DEPTH.get() + 1)
        invocation_token = bind_current_invocation_id(invocation_id)
        extra_token = _EXECUTION_EXTRAS.set({})
        started_at = datetime.now(timezone.utc)
        status = "succeeded"
        error: str | None = None
        caught: Exception | None = None
        result = None
        try:
            try:
                result = original(*args, **kwargs)
            except Exception as exc:
                # Do not catch BaseException (KeyboardInterrupt, SystemExit): those
                # must propagate immediately without audit I/O.
                caught = exc
                status = "failed"
                error = type(exc).__name__
            finished_at = datetime.now(timezone.utc)
            try:
                record_task_invocation(
                    task_name=qualified_name,
                    status=status,
                    started_at=started_at,
                    finished_at=finished_at,
                    error=error,
                    invocation_id=invocation_id,
                )
            except Exception as audit_exc:
                # Never mask the original task failure with an audit delivery error.
                if caught is not None:
                    raise caught from audit_exc
                raise
            if caught is not None:
                raise caught
            return result
        finally:
            reset_current_invocation_id(invocation_token)
            _EXECUTION_EXTRAS.reset(extra_token)
            _AUDIT_DEPTH.reset(depth_token)

    task.body = body
    task._arranger_task_audit_wrapped = True
    return task


def add_audited_task(
    collection: Collection,
    task: Task,
    name: str | None = None,
    *,
    namespace: str,
) -> None:
    """Register a task on a collection with CLI audit wrapping."""

    registered_name = to_kebab(name or task.name)
    if not registered_name:
        raise ValueError(">> Cannot audit a task without a registered name.")
    qualified_name = f"{namespace}.{registered_name}"
    collection.add_task(
        wrap_task_for_audit(task, qualified_name=qualified_name),
        name,
    )
