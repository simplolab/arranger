"""Publish operation events linked to the active Invoke invocation."""

from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import sha256
import os
from pathlib import Path
from subprocess import CalledProcessError
from uuid import uuid4
import warnings
from urllib.parse import urlsplit

from arranger_automation.sdlc.invocation import current_invocation_id, execution_context
from arranger_automation.sdlc.operation_event_journal import OperationEventJournal
from arranger_automation.sdlc.postgres_operation_event_store import (
    PostgresOperationEventStore,
)
from arranger_automation.sdlc.task_audit import record_task_invocation

from .store import connect, query


@contextmanager
def operation(
    kind: str,
    task: str,
    *,
    correlation_id: str | None = None,
    delivery_observer=None,
    **payload,
):
    if not os.environ.get("ARRANGER_METADATA_WRITER_URL"):
        yield payload
        return

    started = datetime.now(timezone.utc)
    active_invocation = current_invocation_id()
    invocation_id = active_invocation or uuid4().hex
    operation_id = uuid4().hex
    execution = execution_context(task, invocation_id)
    # Keep retries for different metadata databases separate, without putting
    # credentials into the directory name.
    database = urlsplit(os.environ["ARRANGER_METADATA_WRITER_URL"])
    identity = f"{database.hostname}:{database.port}/{database.path}"
    spool_root = Path(
        os.environ.get(
            "ARRANGER_METADATA_SPOOL_DIR",
            str(Path.home() / ".arranger" / "metadata-spool"),
        )
    ).expanduser()
    spool_dir = spool_root / sha256(identity.encode()).hexdigest()[:20]
    event_journal = OperationEventJournal(
        spool_dir=spool_dir,
        event_store=PostgresOperationEventStore(
            connection_factory=connect, query_loader=query
        ),
    )
    replay = event_journal.replay_spool()
    if replay.failed:
        warnings.warn(f"Could not replay {replay.failed} journal events.", stacklevel=2)

    def record(phase, status, timestamp):
        delivery = event_journal.emit(
            event_type=f"{kind}.{phase}",
            operation_id=operation_id,
            status=status,
            execution=execution,
            payload=payload,
            correlation_id=correlation_id or execution["trace_id"],
            occurred_at=timestamp,
        )
        if delivery_observer is not None:
            delivery_observer(delivery)
        if not delivery.delivered:
            warnings.warn(
                f"Journal operation {operation_id} was queued for retry.",
                stacklevel=2,
            )

    record("started", "running", started)
    failure = None
    try:
        yield payload
    except BaseException as exc:
        failure = type(exc).__name__
        payload["error_type"] = failure
        if isinstance(exc, CalledProcessError):
            payload["exit_code"] = exc.returncode
        raise
    finally:
        finished = datetime.now(timezone.utc)
        status = "failed" if failure else "succeeded"
        record("finished", status, finished)
        if active_invocation is None:
            record_task_invocation(
                task_name=task,
                status=status,
                started_at=started,
                finished_at=finished,
                error=failure,
                invocation_id=invocation_id,
            )
