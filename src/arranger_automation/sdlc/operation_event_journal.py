from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import json
import os
from pathlib import Path
from typing import Any
import uuid

from .postgres_operation_event_store import PostgresOperationEventStore
from .invocation import (
    current_invocation_id,
    bind_current_invocation_id,
    reset_current_invocation_id,
)

SCHEMA_VERSION = 1

VALID_EVENT_STATUSES = {
    "build.started": {"running"},
    "build.finished": {"succeeded", "failed"},
    "deployment.started": {"running"},
    "deployment.finished": {"succeeded", "failed"},
    "terraform.started": {"running"},
    "terraform.finished": {"succeeded", "failed"},
    "test.started": {"running"},
    "test.finished": {"succeeded", "failed"},
    "manual.started": {"running"},
    "manual.finished": {"succeeded", "failed"},
    "tool.started": {"running"},
    "tool.finished": {"succeeded", "failed"},
    "ansible.started": {"running"},
    "ansible.finished": {"succeeded", "failed"},
}


def _default_spool_dir() -> Path:
    configured = os.getenv("ARRANGER_METADATA_SPOOL_DIR")
    if configured:
        return Path(configured).expanduser()
    return Path.home() / ".arranger" / "metadata-spool"


@dataclass(frozen=True)
class EventDeliveryResult:
    delivered: bool
    event_id: str
    spool_path: str | None
    error: str | None


@dataclass(frozen=True)
class SpoolReplayResult:
    delivered: int
    failed: int


class OperationEventJournal:
    """Write build and deployment lifecycle events directly to PostgreSQL."""

    def __init__(
        self,
        *,
        event_store: Any | None = None,
        spool_dir: str | Path | None = None,
    ) -> None:
        self.event_store = event_store or PostgresOperationEventStore()
        self.spool_dir = (
            Path(spool_dir).expanduser()
            if spool_dir is not None
            else _default_spool_dir()
        )

    def ensure_ready(self) -> None:
        """Set the metadata schema up once, before parallel writers start.

        The first writers race each other through schema setup, and the losers
        spool their events instead of recording them. Callers that emit from a
        thread pool must warm the store first.
        """
        with self.event_store.open_connection() as connection:
            with connection.cursor() as cursor:
                self.event_store.initialize_schema(cursor)
        self.event_store.mark_schema_initialized()

    def emit(
        self,
        *,
        event_type: str,
        operation_id: str,
        status: str,
        execution: dict[str, Any],
        payload: dict[str, Any],
        correlation_id: str | None = None,
        event_id: str | None = None,
        occurred_at: datetime | None = None,
        refresh_existing_context: bool = False,
    ) -> EventDeliveryResult:
        self._validate_contract(
            event_type=event_type,
            operation_id=operation_id,
            status=status,
        )
        event_id = event_id or uuid.uuid4().hex
        occurred_at = occurred_at or datetime.now(timezone.utc)
        if occurred_at.tzinfo is None:
            raise ValueError(">> occurred_at must be timezone-aware.")
        occurred_at = occurred_at.astimezone(timezone.utc)
        execution = dict(execution)
        invocation_id = current_invocation_id()
        if invocation_id and not refresh_existing_context:
            execution["invocation_id"] = invocation_id
        event = {
            "schema_version": SCHEMA_VERSION,
            "event_id": event_id,
            "operation_id": operation_id,
            "correlation_id": correlation_id or os.getenv("ARRANGER_CORRELATION_ID"),
            "event_type": event_type,
            "occurred_at": occurred_at.isoformat().replace("+00:00", "Z"),
            "status": status,
            "execution": execution,
            "payload": payload,
        }
        if refresh_existing_context:
            # Manual events are append-only facts, but their task can move from
            # active to done after the first import. Refresh only contextual
            # JSON; identity, lifecycle status and timestamps remain immutable.
            event["_refresh_existing_context"] = True

        try:
            self._serialize(event)
            self.event_store.insert_event(event)
        except Exception as exc:
            try:
                spool_path = self._write_spool(event_id=event_id, event=event)
            except Exception as spool_exc:
                return EventDeliveryResult(
                    delivered=False,
                    event_id=event_id,
                    spool_path=None,
                    error=f"{exc}; metadata spool delivery also failed: {spool_exc}",
                )
            return EventDeliveryResult(
                delivered=False,
                event_id=event_id,
                spool_path=str(spool_path),
                error=str(exc),
            )

        return EventDeliveryResult(
            delivered=True,
            event_id=event_id,
            spool_path=None,
            error=None,
        )

    def replay_spool(self) -> SpoolReplayResult:
        if not self.spool_dir.exists():
            return SpoolReplayResult(delivered=0, failed=0)

        delivered = 0
        failed = 0
        for spool_path in sorted(self.spool_dir.glob("*.json")):
            try:
                item = json.loads(spool_path.read_text(encoding="utf-8"))
                if not isinstance(item, dict):
                    raise ValueError(f">> Invalid metadata spool item: {spool_path}.")
                event = item["event"]
                if not isinstance(event, dict):
                    raise ValueError(
                        f">> Invalid metadata event in spool: {spool_path}."
                    )
                self.event_store.insert_event(event)
            except Exception:
                failed += 1
                continue

            spool_path.unlink(missing_ok=True)
            delivered += 1

        return SpoolReplayResult(delivered=delivered, failed=failed)

    @staticmethod
    def _validate_contract(
        *,
        event_type: str,
        operation_id: str,
        status: str,
    ) -> None:
        if event_type not in VALID_EVENT_STATUSES:
            raise ValueError(f">> Unsupported metadata event_type: {event_type}.")
        if status not in VALID_EVENT_STATUSES[event_type]:
            raise ValueError(
                f">> Invalid status '{status}' for metadata event '{event_type}'."
            )
        if not operation_id or not operation_id.strip():
            raise ValueError(">> operation_id must not be empty.")

    @staticmethod
    def _serialize(payload: dict[str, Any]) -> bytes:
        return json.dumps(
            payload,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")

    def _write_spool(
        self,
        *,
        event_id: str,
        event: dict[str, Any],
    ) -> Path:
        self.spool_dir.mkdir(parents=True, exist_ok=True)
        spool_path = self.spool_dir / f"{event_id}.json"
        temporary_path = self.spool_dir / f".{event_id}.tmp"
        temporary_path.write_bytes(self._serialize({"event": event}))
        os.replace(temporary_path, spool_path)
        return spool_path
