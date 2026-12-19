"""Liveness and readiness."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from .. import __version__
from ..build_info import git_sha
from ..config import Settings
from ..dependencies import get_k8s_state_store, get_repository, get_settings
from ..repository import MetadataRepository

router = APIRouter()


@router.get("/api/v1/health")
def health(
    repository: MetadataRepository = Depends(get_repository),
    settings: Settings = Depends(get_settings),
    store: Any = Depends(get_k8s_state_store),
) -> dict[str, Any]:
    """Readiness: reports the catalog freshness so a stale sync is visible."""
    sync = repository.latest_sync()
    return {
        "status": "ok",
        "mode": "live",
        "k8s_snapshots": store is not None,
        "source": "arranger_metadata",
        "environment": settings.environment_name,
        "catalog_synced_at": sync["synced_at"] if sync else None,
        "catalog_service_count": sync["service_count"] if sync else None,
        "version": __version__,
        "git_sha": git_sha(),
    }


@router.get("/healthz")
def healthz() -> str:
    """Liveness only: no database round trip."""
    return "ok"
