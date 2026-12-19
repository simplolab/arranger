"""Publish real CLI operations when the project enables the View writer."""

from contextlib import contextmanager
from datetime import datetime, timezone
import getpass
import json
import os
from uuid import uuid4
import warnings

from .store import connect, query


@contextmanager
def operation(kind: str, task: str, **payload):
    if not os.environ.get("ARRANGER_METADATA_WRITER_URL"):
        yield
        return

    started = datetime.now(timezone.utc)
    operation_id, invocation_id = uuid4().hex, uuid4().hex
    actor = getpass.getuser()
    execution = json.dumps(
        {
            "mode": "local",
            "initiator": actor,
            "invocation_id": invocation_id,
            "trace_id": invocation_id,
            "cli_command": "arranger " + task,
            "origin": {
                "channel": "local",
                "name": actor,
                "user_id": actor,
                "detail": {},
            },
        }
    )

    def record(phase, status, timestamp, error=None):
        with connect() as connection, connection.cursor() as cursor:
            cursor.execute(
                query("insert_event"),
                (
                    uuid4().hex,
                    operation_id,
                    invocation_id,
                    f"{kind}.{phase}",
                    status,
                    timestamp,
                    1,
                    execution,
                    json.dumps(payload),
                ),
            )
            if phase == "finished":
                duration = int((timestamp - started).total_seconds() * 1000)
                cursor.execute(
                    query("insert_task_invocation"),
                    (
                        invocation_id,
                        task,
                        status,
                        started,
                        timestamp,
                        duration,
                        error,
                        actor,
                        None,
                        None,
                        None,
                        None,
                        None,
                        execution,
                    ),
                )

    record("started", "running", started)
    failure = None
    try:
        yield
    except BaseException as error:
        # CLI errors may contain provider credentials or full command arguments.
        failure = type(error).__name__
        raise
    finally:
        try:
            record(
                "finished",
                "failed" if failure else "succeeded",
                datetime.now(timezone.utc),
                failure,
            )
        except Exception as error:
            # Never invite a second apply when only the journal write failed.
            warnings.warn(
                f"Could not finish journal operation {operation_id} ({type(error).__name__})."
            )
