"""PostgreSQL adapter for the operation journal."""

import json
from contextlib import contextmanager


class PostgresOperationEventStore:
    def __init__(self, *, connection_factory=None, query_loader=None):
        self._connection_factory = connection_factory
        self._query_loader = query_loader

    def insert_event(self, event):
        if self._connection_factory is None or self._query_loader is None:
            from arranger_metadata.store import connect, query
        else:
            connect, query = self._connection_factory, self._query_loader
        with connect() as connection, connection.cursor() as cursor:
            cursor.execute(
                query("insert_event"),
                (
                    event["event_id"],
                    event["operation_id"],
                    event.get("correlation_id"),
                    event["event_type"],
                    event["status"],
                    event["occurred_at"],
                    event["schema_version"],
                    json.dumps(event["execution"]),
                    json.dumps(event["payload"]),
                ),
            )

    @contextmanager
    def open_connection(self):
        from arranger_metadata.store import connect

        with connect() as connection:
            yield connection

    def initialize_schema(self, cursor):
        from arranger_metadata.store import migrate

        migrate(cursor)

    def mark_schema_initialized(self):
        pass

    def capture_findings_nightly(self, *, run_id, findings_drift, aggregate_run=False):
        """Store the original fleet findings snapshot in the configured database."""
        if self._connection_factory is None or self._query_loader is None:
            from arranger_metadata.store import connect, query
        else:
            connect, query = self._connection_factory, self._query_loader
        with connect() as connection, connection.cursor() as cursor:
            if aggregate_run:
                cursor.execute(query("count_run_drift_findings"), (run_id,))
                row = cursor.fetchone()
                if row is not None:
                    findings_drift = max(findings_drift, int(row[0]))
            cursor.execute(query("count_still_failing"))
            row = cursor.fetchone()
            if row is None:
                raise RuntimeError("Findings snapshot count returned no row.")
            terraform, kubernetes, tests = (int(value) for value in row)
            cursor.execute(
                query("upsert_findings_nightly"),
                (run_id, findings_drift, terraform, kubernetes, tests),
            )
        return {
            "findings_drift": findings_drift,
            "findings_terraform": terraform,
            "findings_kubernetes": kubernetes,
            "findings_tests": tests,
        }
