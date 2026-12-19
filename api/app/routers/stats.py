"""Statistics endpoints: activity over time and catalog size over time."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query

from ..config import Settings
from ..dependencies import get_repository, get_settings, get_timezone
from ..repository import MetadataRepository

router = APIRouter(prefix="/api/v1/stats")

DEFAULT_ACTIVITY_DAYS = 30
DEFAULT_INVENTORY_DAYS = 90
ENVIRONMENT_LIMIT = 15


def _days(requested: int, settings: Settings) -> int:
    return min(requested, settings.max_stats_days)


@router.get("/activity")
def activity(
    days: int = Query(default=DEFAULT_ACTIVITY_DAYS, ge=1),
    environments: int = Query(default=ENVIRONMENT_LIMIT, ge=1),
    tz: str = Depends(get_timezone),
    settings: Settings = Depends(get_settings),
    repository: MetadataRepository = Depends(get_repository),
) -> dict[str, Any]:
    """Finished operations per day, plus the environment and tenant breakdowns.

    `environments` is how many of the busiest to name one by one; the ones left
    out are summed into `by_environment_other` rather than dropped.
    """
    return repository.activity(
        days=_days(days, settings),
        tz=tz,
        environment_limit=min(environments, settings.max_limit),
    )


@router.get("/quality")
def quality(
    days: int = Query(default=DEFAULT_ACTIVITY_DAYS, ge=1),
    tz: str = Depends(get_timezone),
    settings: Settings = Depends(get_settings),
    repository: MetadataRepository = Depends(get_repository),
) -> dict[str, Any]:
    """Outcomes, durations and authorship behind the raw operation counts."""
    return repository.quality(days=_days(days, settings), tz=tz)


@router.get("/delivery")
def delivery(
    days: int = Query(default=DEFAULT_ACTIVITY_DAYS, ge=1),
    tz: str = Depends(get_timezone),
    settings: Settings = Depends(get_settings),
    repository: MetadataRepository = Depends(get_repository),
) -> dict[str, Any]:
    """Release versions, applies by layer, and whether a test ran before them."""
    return repository.delivery(days=_days(days, settings), tz=tz)


@router.get("/drift")
def drift(
    days: int = Query(default=DEFAULT_ACTIVITY_DAYS, ge=1),
    tz: str = Depends(get_timezone),
    settings: Settings = Depends(get_settings),
    repository: MetadataRepository = Depends(get_repository),
) -> dict[str, Any]:
    """The nightly terraform drift scan, one point per day.

    A day the scan did not run answers with `run_id: null` and zeros: the night
    the job never ran is as much of a finding as a night full of drift.
    """
    return repository.drift(days=_days(days, settings), tz=tz)


@router.get("/stands")
def stands(
    days: int = Query(default=DEFAULT_ACTIVITY_DAYS, ge=1),
    tz: str = Depends(get_timezone),
    settings: Settings = Depends(get_settings),
    repository: MetadataRepository = Depends(get_repository),
) -> dict[str, Any]:
    """The disposable stands: state of each, operations per day, who uses them.

    Set API_STAND_ENVIRONMENTS to select the stands and their order.
    """
    return repository.stands(
        days=_days(days, settings),
        tz=tz,
        environments=settings.stand_environments,
        ttl_days=settings.stand_ttl_days,
    )


@router.get("/inventory")
def inventory(
    days: int = Query(default=DEFAULT_INVENTORY_DAYS, ge=1),
    tz: str = Depends(get_timezone),
    settings: Settings = Depends(get_settings),
    repository: MetadataRepository = Depends(get_repository),
) -> dict[str, Any]:
    """Catalog entity counts as of the last sync of each day.

    Days without a sync are absent: the catalog is only measured when it is
    synced, and inventing a carried-over value would fake a measurement.
    """
    return repository.inventory(days=_days(days, settings), tz=tz)
