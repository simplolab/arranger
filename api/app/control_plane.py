"""Read-only HTTP client for the ARRANGER task control plane."""

from __future__ import annotations

import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)


class ControlPlaneUnavailable(RuntimeError):
    pass


class ControlPlaneResponseError(RuntimeError):
    def __init__(self, status_code: int, detail: str):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


class ControlPlaneReader:
    def __init__(
        self,
        base_url: str,
        token: str,
        *,
        client: httpx.Client | None = None,
        timeout_seconds: float = 10,
    ):
        if not base_url or not token:
            raise ValueError("Control-plane URL and read token are required")
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.client = client or httpx.Client(timeout=timeout_seconds)
        self._owns_client = client is None

    def close(self) -> None:
        if self._owns_client:
            self.client.close()

    def _get(
        self,
        path: str,
        *,
        params: dict[str, Any] | None = None,
    ) -> Any:
        logger.info("control_plane_request_started path=%s", path)
        try:
            response = self.client.get(
                f"{self.base_url}{path}",
                params=params,
                headers={"Authorization": f"Bearer {self.token}"},
            )
        except httpx.RequestError as exc:
            logger.warning(
                "control_plane_request_failed path=%s error=%s",
                path,
                type(exc).__name__,
            )
            raise ControlPlaneUnavailable("Control plane is unavailable") from exc
        logger.info(
            "control_plane_request_finished path=%s status=%s",
            path,
            response.status_code,
        )
        if not response.is_success:
            try:
                detail = str(response.json()["detail"])
            except (KeyError, TypeError, ValueError):
                detail = f"Control plane returned HTTP {response.status_code}"
            raise ControlPlaneResponseError(response.status_code, detail)
        if response.status_code == 204 or not response.content:
            return None
        return response.json()

    def health(self) -> dict[str, Any]:
        liveness = self._get("/healthz")
        readiness = self._get("/readyz")
        info = self._get("/api/v1/info")
        live = liveness["status"] == "ok"
        ready = readiness["status"] == "ready"
        return {
            "status": "ready" if live and ready else "not_ready",
            "liveness": live,
            "readiness": ready,
            "source_revision": info["source_revision"],
            "retention_seconds": info["retention_seconds"],
        }

    def tasks(self, *, status: str, limit: int, offset: int) -> dict[str, Any]:
        return self._get(
            "/api/v1/tasks",
            params={"status": status, "limit": limit, "offset": offset},
        )

    def task(self, task_id: str) -> dict[str, Any]:
        return self._get(f"/api/v1/tasks/{task_id}")

    def result(self, task_id: str) -> dict[str, Any]:
        return self._get(f"/api/v1/tasks/{task_id}/result")

    def schedules(self) -> dict[str, Any]:
        return self._get("/api/v1/schedules")

    def schedule(self, schedule_id: str) -> dict[str, Any]:
        return self._get(f"/api/v1/schedules/{schedule_id}")
