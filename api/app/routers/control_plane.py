"""Read-only ARRANGER task control-plane monitor."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query

from ..control_plane import (
    ControlPlaneReader,
    ControlPlaneResponseError,
    ControlPlaneUnavailable,
)
from ..dependencies import get_control_plane_reader

router = APIRouter(prefix="/api/v1/control-plane")

TASK_STATUSES = (
    "queued",
    "claimed",
    "job_created",
    "running",
    "succeeded",
    "failed",
    "timed_out",
)


def _forward(call: Callable[[], Any]) -> Any:
    try:
        return call()
    except ControlPlaneUnavailable as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except ControlPlaneResponseError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


def _task_statuses(value: str) -> str:
    if value == "all":
        return value
    statuses = value.split(",")
    if (
        not statuses
        or any(not item or item not in TASK_STATUSES for item in statuses)
        or "all" in statuses
    ):
        raise HTTPException(status_code=422, detail="Task status is invalid")
    return ",".join(dict.fromkeys(statuses))


@router.get("/health")
def health(reader: ControlPlaneReader = Depends(get_control_plane_reader)):
    return _forward(reader.health)


@router.get("/tasks")
def tasks(
    status: str = Query(default="all"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    reader: ControlPlaneReader = Depends(get_control_plane_reader),
):
    normalized_status = _task_statuses(status)
    return _forward(
        lambda: reader.tasks(
            status=normalized_status,
            limit=limit,
            offset=offset,
        )
    )


@router.get("/tasks/{task_id}")
def task(
    task_id: UUID,
    reader: ControlPlaneReader = Depends(get_control_plane_reader),
):
    return _forward(lambda: reader.task(str(task_id)))


@router.get("/tasks/{task_id}/result")
def result(
    task_id: UUID,
    reader: ControlPlaneReader = Depends(get_control_plane_reader),
):
    return _forward(lambda: reader.result(str(task_id)))


@router.get("/schedules")
def schedules(reader: ControlPlaneReader = Depends(get_control_plane_reader)):
    return _forward(reader.schedules)


@router.get("/schedules/{schedule_id}")
def schedule(
    schedule_id: UUID,
    reader: ControlPlaneReader = Depends(get_control_plane_reader),
):
    return _forward(lambda: reader.schedule(str(schedule_id)))
