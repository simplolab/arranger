"""Read model over the arranger_metadata schema."""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any

from psycopg_pool import ConnectionPool

from . import queries
from .config_source import config_sources
from .image_owner import image_repo_owners
from .db import cursor
from .normalize import (
    activity_series,
    channel_initiator,
    delivery_report,
    drift_days,
    drift_run,
    drift_stack_row,
    duration_ms,
    duration_rows,
    environment_breakdown,
    event_row,
    initiator_rows,
    invocation_row,
    trace_event_row,
    lifecycle_row,
    normalize_payload,
    outcome_rows,
    quality_days,
    short_initiator,
    stands_report,
    user_rows,
)

# How far back the red findings look for a pair's last operation.
ACTIVITY_WINDOW = "90 days"


def environment_status(last_operation: dict[str, Any] | None) -> str:
    if last_operation is None:
        return "idle"
    if last_operation["status"] == "failed":
        return "failed"
    if last_operation["status"] == "running":
        return "running"
    return "ok"


def _stalled_apply(op: dict[str, Any] | None) -> bool:
    """An apply still marked running after the stall window. The journal row stays running."""
    return bool(op and op.get("stalled") and op.get("action") == "apply")


def _running_paints(op: dict[str, Any] | None) -> bool:
    """Amber for a running diff or check, or a running apply/delete/deploy/destroy."""
    if op is None or op.get("status") != "running" or op.get("stalled"):
        return False
    action = op.get("action") or ""
    kind = (op.get("event_type") or "").split(".")[0]
    if action == "diff":
        return True
    if kind == "deployment" and action in ("apply", "delete"):
        return True
    if kind == "terraform" and action in ("deploy", "destroy"):
        return True
    if kind == "ansible" and action in ("apply", "check"):
        return True
    return False


def lamp_status(latest: dict[str, Any] | None, mutating: dict[str, Any] | None) -> str:
    """Green/red from the last apply or delete. A test does not paint the lamp."""
    if _running_paints(latest):
        return "running"
    if _stalled_apply(latest) or _stalled_apply(mutating):
        return "failed"
    return environment_status(mutating)


def inventory_status(
    latest: dict[str, Any] | None,
    mutating: dict[str, Any] | None,
    host_statuses: list[str],
) -> str:
    """Lamp of an inventory from its nodes. A group run paints it only while it runs."""
    if not host_statuses:
        return lamp_status(latest, mutating)
    if "running" in host_statuses or _running_paints(latest):
        return "running"
    if "failed" in host_statuses or _stalled_apply(latest) or _stalled_apply(mutating):
        return "failed"
    if all(status == "ok" for status in host_statuses):
        return "ok"
    return "idle"


# A git commit id as the secrets stack records it: 7 to 40 hex digits.
_GIT_SHA = re.compile(r"[0-9a-fA-F]{7,40}")


def lifecycle_op(row: dict[str, Any], *, prefix: str = "") -> dict[str, Any] | None:
    operation_id = row[f"{prefix}operation_id"]
    if operation_id is None:
        return None
    payload = normalize_payload(row[f"{prefix}payload"])
    execution = row[f"{prefix}execution"] or {}
    started_at = row[f"{prefix}started_at"]
    finished_at = row[f"{prefix}finished_at"]
    return {
        "operation_id": operation_id,
        "status": row[f"{prefix}status"],
        "event_type": row[f"{prefix}event_type"],
        "occurred_at": row[f"{prefix}occurred_at"],
        "started_at": started_at,
        "finished_at": finished_at,
        "duration_ms": duration_ms(started_at, finished_at),
        "initiator": channel_initiator(
            short_initiator(execution.get("initiator")), execution.get("mode")
        ),
        "action": payload.get("action"),
        "services": payload.get("services") or [],
        "codebuild_build_id": execution.get("codebuild_build_id") or None,
        "secrets_git_sha": secrets_git_sha(payload),
    }


def secrets_git_sha(payload: dict[str, Any]) -> str | None:
    """The commit of the secrets configuration, when recorded."""
    value = payload.get("secrets_git_sha")
    if isinstance(value, str) and _GIT_SHA.fullmatch(value):
        return value
    return None


def rolled_out(row: dict[str, Any]) -> dict[str, Any] | None:
    """What a host's last successful apply rolled out. Older runs lack the fields."""
    operation_id = row["success_operation_id"]
    if operation_id is None:
        return None
    payload = row["success_payload"] or {}
    execution = row["success_execution"] or {}
    return {
        "operation_id": operation_id,
        "source": payload.get("source"),
        "playbook": payload.get("playbook"),
        "arranger_git_ref": execution.get("arranger_git_ref"),
        "arranger_git_branch": execution.get("arranger_git_branch"),
        "ansible_version": payload.get("ansible_version"),
        "ansible_core_version": payload.get("ansible_core_version"),
        "devops_git_ref": payload.get("devops_git_ref"),
        "devops_git_sha": payload.get("devops_git_sha"),
    }


def stack_last_by_tenant(
    deployed_in_tenants: list[str] | None,
    stack_id: str,
    activity: dict[tuple[str, str], dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    """Lamp payload per tenant that has a terraform operation for this stack."""
    last_by_tenant: dict[str, dict[str, Any]] = {}
    for tenant in deployed_in_tenants or []:
        entry = activity.get((tenant, stack_id))
        if not entry:
            continue
        last_op = entry["last_operation"]
        mutating = entry.get("last_mutating_operation")
        last_by_tenant[tenant] = {
            "status": lamp_status(last_op, mutating),
            "last_operation": last_op,
            "last_mutating_operation": mutating,
            "operations": entry["operations"],
        }
    return last_by_tenant


class MetadataRepository:
    def __init__(self, pool: ConnectionPool, *, stalled_after_minutes: int = 60):
        self._pool = pool
        self._stalled_after_minutes = stalled_after_minutes

    def _all(self, sql: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        with cursor(self._pool) as cur:
            cur.execute(sql, params or {})
            return cur.fetchall()

    def _one(self, sql: str, params: dict[str, Any] | None = None) -> dict[str, Any] | None:
        with cursor(self._pool) as cur:
            cur.execute(sql, params or {})
            return cur.fetchone()

    def check_health(self) -> bool:
        return self._one(queries.HEALTH) is not None

    def latest_sync(self) -> dict[str, Any] | None:
        return self._one(queries.LATEST_SYNC)

    def tenants(self) -> list[dict[str, Any]]:
        return self._all(queries.TENANTS)

    def tenant(self, name: str) -> dict[str, Any] | None:
        return self._one(queries.TENANT, {"name": name})

    def environments(self, tenant: str | None = None, *, days: int = 30) -> list[dict[str, Any]]:
        rows = self._all(queries.ENVIRONMENTS, {"tenant": tenant})
        activity = self._environment_activity(days)
        return [self._with_activity(row, activity) for row in rows]

    def environment(self, name: str, *, days: int = 30) -> dict[str, Any] | None:
        row = self._one(queries.ENVIRONMENT, {"name": name})
        if row is None:
            return None
        return self._with_activity(row, self._environment_activity(days))

    def _environment_activity(self, days: int) -> dict[str, dict[str, Any]]:
        rows = self._all(queries.ENVIRONMENT_ACTIVITY, {"window": f"{days} days"})
        activity: dict[str, dict[str, Any]] = {}
        for row in rows:
            activity[row["environment"]] = {
                "last_operation": lifecycle_op(row),
                "last_mutating_operation": lifecycle_op(row, prefix="mutating_"),
                "operations": row["operations"],
                "operations_7d": row["operations_7d"],
            }
        return activity

    @staticmethod
    def _with_activity(row: dict[str, Any], activity: dict[str, dict[str, Any]]) -> dict[str, Any]:
        entry = activity.get(
            row["name"],
            {
                "last_operation": None,
                "last_mutating_operation": None,
                "operations": 0,
                "operations_7d": 0,
            },
        )
        enriched = dict(row)
        enriched.update(entry)
        enriched["status"] = lamp_status(entry["last_operation"], entry["last_mutating_operation"])
        return enriched

    def services(
        self, environment: str | None = None, tenant: str | None = None
    ) -> list[dict[str, Any]]:
        return self._all(queries.SERVICES, {"environment": environment, "tenant": tenant})

    def service(self, name: str) -> dict[str, Any] | None:
        row = self._one(queries.SERVICE, {"name": name})
        if row is None:
            return None
        environments = self._all(queries.SERVICE_ENVIRONMENTS, {"name": name})
        detail = dict(row)
        detail["environments"] = [item["environment_name"] for item in environments]
        detail["tenants"] = sorted({item["tenant_name"] for item in environments})
        detail["runtime_images"] = {
            item["environment_name"]: item["image_name"]
            for item in environments
            if item.get("image_name")
        }
        detail["runtime_image_repos"] = self._runtime_image_repos(detail["runtime_images"])
        detail["config_sources"] = config_sources(environments)
        detail["dependencies"] = self._all(queries.SERVICE_DEPENDENCIES, {"name": name})
        detail["repos"] = self.service_repos(name)
        return detail

    def service_repos(self, name: str) -> list[dict[str, Any]]:
        return self._all(queries.SERVICE_REPOS, {"name": name})

    def _runtime_image_repos(self, runtime_images: dict[str, str]) -> dict[str, dict]:
        images = sorted({name for name in runtime_images.values() if name})
        if not images:
            return {}
        rows = self._all(queries.IMAGE_SERVICE_OWNERS, {"images": images})
        owners = image_repo_owners(rows)
        return {
            environment: owners[image]
            for environment, image in runtime_images.items()
            if image in owners
        }

    def dependencies(self, service: str | None = None) -> list[dict[str, Any]]:
        return self._all(queries.DEPENDENCIES, {"service": service})

    def terraform_stacks(
        self, tenant: str | None = None, *, days: int = 30
    ) -> list[dict[str, Any]]:
        rows = self._all(queries.TERRAFORM_STACKS, {"tenant": tenant})
        activity = self._stack_activity(days)
        return [
            dict(
                row,
                last_by_tenant=stack_last_by_tenant(
                    row.get("deployed_in_tenants"), row["id"], activity
                ),
            )
            for row in rows
        ]

    def _stack_activity(self, days: int) -> dict[tuple[str, str], dict[str, Any]]:
        rows = self._all(queries.STACK_ACTIVITY, {"window": f"{days} days"})
        activity: dict[tuple[str, str], dict[str, Any]] = {}
        for row in rows:
            activity[(row["tenant"], row["stack"])] = {
                "last_operation": lifecycle_op(row),
                "last_mutating_operation": lifecycle_op(row, prefix="mutating_"),
                "operations": row["operations"],
            }
        return activity

    def red_service_pairs(self) -> list[dict[str, Any]]:
        """Environment+service pairs whose last mutating operation failed."""
        return self._all(queries.RED_SERVICE_PAIRS, {"window": ACTIVITY_WINDOW})

    def red_test_pairs(self) -> list[dict[str, Any]]:
        """Tests whose latest run of that selector in an environment failed."""
        return self._all(queries.RED_TEST_PAIRS, {"window": ACTIVITY_WINDOW})

    def latest_drift_run(self) -> dict[str, Any]:
        """Summary of the last nightly drift scan, or the empty one if none ran."""
        return drift_run(self._one(queries.LATEST_DRIFT_RUN))

    def latest_drift_run_stacks(self, tenant: str | None = None) -> dict[str, Any]:
        """The stacks of that same run. The run id comes from its own query so a
        `tenant` that matched nothing still names the run it looked in."""
        run = self._one(queries.LATEST_DRIFT_RUN_ID)
        rows = self._all(queries.LATEST_DRIFT_RUN_STACKS, {"tenant": tenant})
        return {
            "run_id": run["run_id"] if run else None,
            "items": [drift_stack_row(row) for row in rows],
        }

    def terraform_stack_dependencies(self) -> list[dict[str, Any]]:
        return self._all(queries.TERRAFORM_STACK_DEPENDENCIES)

    def terraform_tiers(self) -> list[dict[str, Any]]:
        return self._all(queries.TERRAFORM_TIERS)

    def ansible_inventories(self, *, days: int = 30) -> list[dict[str, Any]]:
        params = {"window": f"{days} days"}
        rows = self._all(queries.ANSIBLE_INVENTORIES, params)
        host_rows = {
            (row["inventory"], row["host"]): row for row in self._all(queries.ANSIBLE_HOSTS, params)
        }
        now = datetime.now(timezone.utc)
        after = timedelta(minutes=self._stalled_after_minutes)
        inventories = []
        for row in rows:
            last = lifecycle_op(row)
            mutating = lifecycle_op(row, prefix="mutating_")
            hosts = [
                self._ansible_host(
                    host, host_rows[(row["name"], host["name"])], now=now, after=after
                )
                for host in row["hosts"]
            ]
            lamp_last, lamp_mutating = self._lamp_ops(last, mutating, now=now, after=after)
            inventories.append(
                {
                    "name": row["name"],
                    "description": row["description"],
                    "dynamic": row["dynamic"],
                    "groups": row["groups"],
                    "hosts": hosts,
                    "host_count": len(hosts),
                    "first_seen_at": row["first_seen_at"],
                    "last_synced_at": row["last_synced_at"],
                    "status": inventory_status(
                        lamp_last, lamp_mutating, [host["status"] for host in hosts]
                    ),
                    "last_operation": last,
                    "last_mutating_operation": mutating,
                    "operations": row["operations"],
                }
            )
        return inventories

    @staticmethod
    def _lamp_ops(
        last: dict[str, Any] | None,
        mutating: dict[str, Any] | None,
        *,
        now: datetime,
        after: timedelta,
    ) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
        """Copies the lamp reads. A stalled run keeps `running` on the operation itself."""

        def mark(op: dict[str, Any] | None) -> dict[str, Any] | None:
            if op is None or op.get("status") != "running":
                return op
            started = op.get("started_at") or op.get("occurred_at")
            if started is None:
                return op
            if started.tzinfo is None:
                started = started.replace(tzinfo=timezone.utc)
            if now - started < after:
                return op
            return {**op, "stalled": True}

        return mark(last), mark(mutating)

    def _ansible_host(
        self, host: dict[str, Any], row: dict[str, Any], *, now: datetime, after: timedelta
    ) -> dict[str, Any]:
        last = lifecycle_op(row)
        mutating = lifecycle_op(row, prefix="mutating_")
        lamp_last, lamp_mutating = self._lamp_ops(last, mutating, now=now, after=after)
        return {
            **host,
            "status": lamp_status(lamp_last, lamp_mutating),
            "last_operation": last,
            "last_mutating_operation": mutating,
            "last_success_at": row["success_occurred_at"],
            "last_success": rolled_out(row),
            "operations": row["operations"],
        }

    def ceph_clusters(self) -> list[dict[str, Any]]:
        return self._all(queries.CEPH_CLUSTERS)

    def secret_keys(self, tenant: str | None = None) -> list[dict[str, Any]]:
        return self._all(queries.DEPLOYED_SECRET_KEYS, {"tenant": tenant})

    def users(self, *, days: int | None = None, tz: str = "UTC") -> dict[str, Any]:
        """Everyone who ran something, from the journal, the audit trail and manual history.

        `days` is the journal's calendar; `None` is all time.
        """
        criteria = {
            "window": None if days is None else f"{days - 1} days",
            "calendar": days is not None,
            "tz": tz,
        }
        items = user_rows(
            operations=self._all(queries.USER_OPERATIONS, criteria),
            runs=self._all(queries.USER_RUNS, criteria),
            manual=self._all(queries.USER_MANUAL, criteria),
        )
        return {"items": items, "total": len(items)}

    def operations(
        self,
        *,
        environment: str | None = None,
        touching: str | None = None,
        tenant: str | None = None,
        service: str | None = None,
        service_on: str | None = None,
        status: str | None = None,
        kind: str | None = None,
        stack: str | None = None,
        inventory: str | None = None,
        host: str | None = None,
        command: str | None = None,
        by: str | None = None,
        scope: str | None = None,
        changed: bool | None = None,
        group_by: str | None = None,
        days: int | None = 30,
        tz: str = "UTC",
        limit: int,
        offset: int = 0,
    ) -> dict[str, Any]:
        """One page of the feed, and how many operations the filter really matched."""
        stalled_after = f"{self._stalled_after_minutes} minutes"
        # Same calendar as Statistics: today plus the previous `days - 1` midnights.
        # `days` all is unbounded. A running-only page stays a short rolling scan.
        window = None if days is None else f"{days - 1} days"
        calendar = days is not None
        if status == "running" and (days is None or days * 1440 >= self._stalled_after_minutes):
            window = stalled_after
            calendar = False
        criteria = {
            "environment": environment,
            "touching": touching,
            "tenant": tenant,
            "service": service,
            "service_on": service_on,
            "status": status,
            "event_types": queries.operation_event_types(kind),
            "stack": stack,
            "inventory": inventory,
            "host": host,
            "command": command,
            "by": by,
            "scope": scope,
            "changed": None if changed is None else "true" if changed else "false",
            "window": window,
            "calendar": calendar,
            "tz": tz,
            "stalled_after": stalled_after,
        }
        page_query = queries.MANUAL_ISSUE_OPERATIONS if group_by == "issue" else queries.OPERATIONS
        total_query = (
            queries.MANUAL_ISSUES_TOTAL if group_by == "issue" else queries.OPERATIONS_TOTAL
        )
        rows = self._all(page_query, {**criteria, "limit": limit, "offset": offset})
        total = self._one(total_query, criteria)
        return {
            "items": [lifecycle_row(row) for row in rows],
            "total": total["total"],
            "limit": limit,
            "offset": offset,
        }

    def operation_events(self, operation_id: str) -> list[dict[str, Any]]:
        rows = self._all(queries.OPERATION_EVENTS, {"operation_id": operation_id})
        return [event_row(row) for row in rows]

    def task_invocations(
        self,
        *,
        status: str | None = None,
        command: str | None = None,
        days: int | None = None,
        tz: str = "UTC",
        limit: int,
        offset: int = 0,
    ) -> dict[str, Any]:
        """One page of the CLI audit trail, and how many rows the filter matched.

        `days` is the same calendar as the journal. The command cut stays inside it.
        """
        criteria = {
            "status": status,
            "command": command,
            "window": None if days is None else f"{days - 1} days",
            "calendar": days is not None,
            "tz": tz,
        }
        rows = self._all(queries.TASK_INVOCATIONS, {**criteria, "limit": limit, "offset": offset})
        total = self._one(queries.TASK_INVOCATIONS_TOTAL, criteria)
        return {
            "items": [invocation_row(row) for row in rows],
            "total": total["total"],
            "limit": limit,
            "offset": offset,
        }

    def task_invocation(self, invocation_id: str) -> dict[str, Any] | None:
        row = self._one(queries.TASK_INVOCATION, {"invocation_id": invocation_id})
        return invocation_row(row) if row else None

    def trace(self, trace_id: str) -> dict[str, Any] | None:
        """Every audit row and operation event that names this chain, or None."""
        invocations = self._all(queries.TRACE_INVOCATIONS, {"trace_id": trace_id})
        events = self._all(queries.TRACE_EVENTS, {"trace_id": trace_id})
        if not invocations and not events:
            return None
        return {
            "trace_id": trace_id,
            "invocations": [invocation_row(row) for row in invocations],
            "events": [trace_event_row(row) for row in events],
        }

    def activity(self, *, days: int, tz: str, environment_limit: int) -> dict[str, Any]:
        window = {"tz": tz, "window": f"{days - 1} days"}
        environments, other = environment_breakdown(
            self._all(queries.ACTIVITY_BY_ENVIRONMENT, window), limit=environment_limit
        )
        summary = self._one(queries.MANUAL_SUMMARY, window) or {
            "operations": 0,
            "succeeded": 0,
            "failed": 0,
            "rollbacks": 0,
            "tasks": 0,
            "closed_tasks": 0,
        }
        return {
            "window_days": days,
            "timezone": tz,
            "days": activity_series(self._all(queries.ACTIVITY_DAILY, window), days=days, tz=tz),
            "by_environment": environments,
            "by_environment_other": other,
            "by_tenant": self._all(queries.ACTIVITY_BY_TENANT, window),
            "manual": {
                "operations": summary["operations"],
                "succeeded": summary["succeeded"],
                "failed": summary["failed"],
                "rollbacks": summary["rollbacks"],
                "tasks": summary["tasks"],
                "closed_tasks": summary["closed_tasks"],
                "by_domain": self._all(queries.MANUAL_BY_DOMAIN, window),
                "by_environment": self._all(queries.MANUAL_BY_ENVIRONMENT, window),
                "by_tenant": self._all(queries.MANUAL_BY_TENANT, window),
            },
        }

    def quality(self, *, days: int, tz: str) -> dict[str, Any]:
        """Outcome, duration and authorship of the operations in the window."""
        window = {"tz": tz, "window": f"{days - 1} days"}
        return {
            "window_days": days,
            "timezone": tz,
            "days": quality_days(self._all(queries.QUALITY_DAILY, window), days=days, tz=tz),
            "outcomes": outcome_rows(self._all(queries.OUTCOME_BREAKDOWN, window)),
            "durations": duration_rows(self._all(queries.DURATION_PERCENTILES, window)),
            "initiators": initiator_rows(self._all(queries.INITIATOR_BREAKDOWN, window)),
        }

    def delivery(self, *, days: int, tz: str) -> dict[str, Any]:
        """Release semver builds, applies by layer, and the test that preceded them."""
        window = {"tz": tz, "window": f"{days - 1} days"}
        catalog = self._one(queries.RELEASE_SERVICE_COUNT)
        return delivery_report(
            builds=self._all(queries.RELEASE_BUILDS, window),
            deploys=self._all(queries.RELEASE_DEPLOYS, window),
            tests=self._all(queries.RELEASE_TESTS, window),
            service_count=None if catalog is None else catalog["service_count"],
            days=days,
            tz=tz,
        )

    def drift(self, *, days: int, tz: str) -> dict[str, Any]:
        """Daily history of the nightly drift scan, one point per calendar day.

        Still-failing counts ride on `findings_nightly` when Arranger stamped
        that run; this method only SELECTs.
        """
        rows = self._all(queries.DRIFT_DAILY, {"tz": tz, "window": f"{days - 1} days"})
        return {
            "window_days": days,
            "timezone": tz,
            "days": drift_days(rows, days=days, tz=tz),
        }

    def stands(
        self, *, days: int, tz: str, environments: tuple[str, ...], ttl_days: int
    ) -> dict[str, Any]:
        """The disposable stands: who is up, who is past ttl, who works on them."""
        stands = list(environments)
        window = {"tz": tz, "window": f"{days - 1} days", "stands": stands}
        return stands_report(
            states=self._all(queries.STAND_STATES, window),
            sessions=self._all(queries.STAND_SESSIONS, window),
            daily_operations=self._all(queries.STAND_DAILY_OPERATIONS, window),
            daily_tasks=self._all(queries.STAND_DAILY_TASKS, window),
            initiators=self._all(queries.STAND_INITIATORS, window),
            tasks=self._all(queries.STAND_TASKS, window),
            failures=self._all(queries.STAND_FAILURES, window),
            reclaims=self._all(queries.STAND_RECLAIMS, window),
            days=days,
            tz=tz,
            default_ttl_days=ttl_days,
        )

    def inventory(self, *, days: int, tz: str) -> dict[str, Any]:
        rows = self._all(queries.INVENTORY_DAILY, {"tz": tz, "window": f"{days - 1} days"})
        return {"window_days": days, "timezone": tz, "days": rows}
