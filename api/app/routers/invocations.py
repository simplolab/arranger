"""CLI audit trail endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query

from ..dependencies import (
    get_audit_days,
    get_command,
    get_invocation_status,
    get_limit,
    get_repository,
    get_timezone,
)
from ..repository import MetadataRepository

router = APIRouter(prefix="/api/v1")


@router.get("/task-invocations")
def task_invocations(
    status: str | None = Depends(get_invocation_status),
    command: str | None = Depends(get_command),
    days: int | None = Depends(get_audit_days),
    tz: str = Depends(get_timezone),
    limit: int = Depends(get_limit),
    offset: int = Query(default=0, ge=0),
    repository: MetadataRepository = Depends(get_repository),
) -> dict[str, Any]:
    """One page of finished inv tasks, with the number the filter matched."""
    return repository.task_invocations(
        status=status, command=command, days=days, tz=tz, limit=limit, offset=offset
    )


@router.get("/traces/{trace_id}")
def trace(
    trace_id: str, repository: MetadataRepository = Depends(get_repository)
) -> dict[str, Any]:
    """One chain of processes: the audit rows and operation events that share its trace."""
    body = repository.trace(trace_id)
    if body is None:
        raise HTTPException(status_code=404, detail=f"trace '{trace_id}' not found")
    return body


@router.get("/task-invocations/{invocation_id}")
def task_invocation(
    invocation_id: str, repository: MetadataRepository = Depends(get_repository)
) -> dict[str, Any]:
    """One CLI audit row, for an operation that already knows the id."""
    row = repository.task_invocation(invocation_id)
    if row is None:
        raise HTTPException(status_code=404, detail=f"invocation '{invocation_id}' not found")
    return row
