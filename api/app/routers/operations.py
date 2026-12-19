"""Operation feed endpoints."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query

from ..dependencies import (
    get_by,
    get_changed,
    get_command,
    get_kind,
    get_limit,
    get_operations_days,
    get_repository,
    get_scope,
    get_status,
    get_timezone,
)
from ..repository import MetadataRepository

router = APIRouter(prefix="/api/v1")


@router.get("/operations")
def operations(
    environment: str | None = Query(default=None),
    touching: str | None = Query(default=None),
    tenant: str | None = Query(default=None),
    service: str | None = Query(default=None),
    service_on: str | None = Query(default=None),
    stack: str | None = Query(default=None),
    inventory: str | None = Query(default=None),
    host: str | None = Query(default=None),
    command: str | None = Depends(get_command),
    by: str | None = Depends(get_by),
    status: str | None = Depends(get_status),
    kind: str | None = Depends(get_kind),
    scope: str | None = Depends(get_scope),
    changed: bool | None = Depends(get_changed),
    group_by: Literal["issue"] | None = Query(default=None),
    days: int | None = Depends(get_operations_days),
    tz: str = Depends(get_timezone),
    limit: int = Depends(get_limit),
    offset: int = Query(default=0, ge=0),
    repository: MetadataRepository = Depends(get_repository),
) -> dict[str, Any]:
    """One page of the feed, with the number of operations or issues matched."""
    if group_by == "issue" and kind != "manual":
        raise HTTPException(status_code=422, detail="issue grouping requires kind=manual")
    if host is not None and inventory is None:
        raise HTTPException(status_code=422, detail="host requires inventory")
    return repository.operations(
        environment=environment,
        touching=touching,
        tenant=tenant,
        service=service,
        service_on=service_on,
        stack=stack,
        inventory=inventory,
        host=host,
        command=command,
        by=by,
        status=status,
        kind=kind,
        scope=scope,
        changed=changed,
        group_by=group_by,
        days=days,
        tz=tz,
        limit=limit,
        offset=offset,
    )


@router.get("/operations/{operation_id}")
def operation(
    operation_id: str, repository: MetadataRepository = Depends(get_repository)
) -> dict[str, Any]:
    events = repository.operation_events(operation_id)
    if not events:
        raise HTTPException(status_code=404, detail=f"operation '{operation_id}' not found")
    return {"operation_id": operation_id, "events": events}
