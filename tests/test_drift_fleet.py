from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
import pytest

from arranger_cdktn import drift_fleet
from arranger_core.context import Stack, Tenant, Project
from arranger_globals.terraform_drift import resolve_drift_shard, shard_tenants


def test_shards_are_balanced_and_disjoint():
    counts = {"a": 5, "b": 3, "c": 2, "d": 1}
    shards = [
        shard_tenants(list(counts), shard_index=i, shard_count=2, stack_counts=counts)
        for i in range(2)
    ]
    assert set(shards[0]).isdisjoint(shards[1])
    assert set(shards[0]) | set(shards[1]) == set(counts)
    assert (
        abs(sum(counts[x] for x in shards[0]) - sum(counts[x] for x in shards[1])) <= 1
    )
    with pytest.raises(ValueError):
        resolve_drift_shard(shard_index=2, shard_count=2, env={})


def test_discovery_skips_missing_and_reports_errors(monkeypatch, tmp_path):
    stacks = tuple(
        Stack(
            name=name,
            tenant="demo",
            construct=object,
            backend={"local": {"path": "terraform.tfstate"}},
        )
        for name in ("live", "absent", "broken")
    )
    project = Project(tenants=(Tenant("demo"),), stacks=stacks)

    def discover(stack, output):
        if stack.name == "broken":
            raise PermissionError("private detail")
        return stack.name == "live"

    def scan(stack, engine, output, timeout):
        return {
            "scan_status": "clean",
            "infra_drift": False,
            "pending_changes": False,
            "infra_drift_resources": 0,
            "pending_change_resources": 0,
            "drifted_resources": [],
            "changed_resources": [],
        }

    events = []

    @contextmanager
    def operation(
        kind, task, *, correlation_id=None, delivery_observer=None, **payload
    ):
        events.append((correlation_id, payload))
        yield payload

    monkeypatch.setattr(drift_fleet, "state_exists", discover)
    monkeypatch.setattr(drift_fleet, "scan_drift", scan)
    monkeypatch.setattr(drift_fleet, "operation", operation)
    result = drift_fleet.scan_fleet(project, tmp_path, workers=3)
    assert result["counts"] == {"clean": 1, "drift": 0, "error": 1, "skipped": 1}
    assert {x["status"] for x in result["stacks"]} == {"clean", "error", "skipped"}
    assert all(run_id == result["run_id"] for run_id, _ in events)
    assert all(p["scan_scope"] == "fleet" for _, p in events)
    assert (
        next(row for row in result["stacks"] if row["stack"] == "broken")["error_type"]
        == "PermissionError"
    )
    assert "private detail" not in repr(result)


def test_s3_state_discovery_checks_workspace_and_does_not_hide_access_errors(
    monkeypatch, tmp_path
):
    from botocore.exceptions import ClientError
    import boto3

    class S3:
        def __init__(self):
            self.calls = []
            self.error = None

        def head_object(self, **kwargs):
            self.calls.append(kwargs)
            if self.error:
                raise self.error

    fake = S3()
    monkeypatch.setattr(
        boto3, "Session", lambda **kwargs: SimpleNamespace(client=lambda *a, **k: fake)
    )
    monkeypatch.setenv("TF_WORKSPACE", "preview")
    stack = Stack(
        name="infra",
        tenant="demo",
        construct=object,
        backend={
            "s3": {
                "bucket": "example-bucket",
                "key": "infra.tfstate",
                "region": "us-east-1",
            }
        },
    )
    assert drift_fleet.state_exists(stack, tmp_path)
    assert fake.calls[-1] == {
        "Bucket": "example-bucket",
        "Key": "env:/preview/infra.tfstate",
    }
    fake.error = ClientError(
        {"Error": {"Code": "404"}, "ResponseMetadata": {"HTTPStatusCode": 404}},
        "HeadObject",
    )
    assert not drift_fleet.state_exists(stack, tmp_path)
    fake.error = ClientError(
        {
            "Error": {"Code": "NoSuchBucket"},
            "ResponseMetadata": {"HTTPStatusCode": 404},
        },
        "HeadObject",
    )
    with pytest.raises(ClientError):
        drift_fleet.state_exists(stack, tmp_path)


def test_local_workspace_discovery_uses_workspace_state(monkeypatch, tmp_path):
    stack = Stack(
        name="infra",
        tenant="demo",
        construct=object,
        backend={"local": {"path": "custom.tfstate"}},
    )
    directory = drift_fleet.stack_directory(stack, tmp_path)
    (directory / ".terraform").mkdir(parents=True)
    (directory / ".terraform" / "environment").write_text("preview")
    workspace_state = (
        directory / "terraform.tfstate.d" / "preview" / "terraform.tfstate"
    )
    workspace_state.parent.mkdir(parents=True)
    workspace_state.touch()
    monkeypatch.delenv("TF_WORKSPACE", raising=False)
    assert drift_fleet.state_exists(stack, tmp_path)
    monkeypatch.setenv("TF_WORKSPACE", "default")
    assert not drift_fleet.state_exists(stack, tmp_path)


def test_duplicate_s3_state_rejected_across_shards(tmp_path):
    first = Stack(
        name="infra",
        tenant="alpha",
        construct=object,
        backend={"s3": {"bucket": "bucket", "key": "same", "region": "us-east-1"}},
    )
    second = Stack(
        name="infra",
        tenant="beta",
        construct=object,
        backend={"s3": {"bucket": "bucket", "key": "same"}},
    )
    project = Project(tenants=(Tenant("alpha"), Tenant("beta")), stacks=(first, second))
    with pytest.raises(ValueError, match="share a Terraform state"):
        drift_fleet.scan_fleet(project, tmp_path, shard_index=0, shard_count=2)


def test_undelivered_events_are_counted(monkeypatch, tmp_path):
    stack = Stack(
        name="infra",
        tenant="demo",
        construct=object,
        backend={"local": {"path": "terraform.tfstate"}},
    )
    project = Project(tenants=(Tenant("demo"),), stacks=(stack,))
    monkeypatch.setattr(drift_fleet, "state_exists", lambda *args: False)
    monkeypatch.setenv("ARRANGER_METADATA_WRITER_URL", "postgresql://test/test")

    @contextmanager
    def operation(
        kind, task, *, correlation_id=None, delivery_observer=None, **payload
    ):
        delivery_observer(SimpleNamespace(delivered=False))
        yield payload
        delivery_observer(SimpleNamespace(delivered=False))

    monkeypatch.setattr(drift_fleet, "operation", operation)
    result = drift_fleet.scan_fleet(project, tmp_path)
    assert result["undelivered_events"] == 2
    assert result["event_journal_available"]
    assert result["findings_snapshot"] is None


def test_empty_filters_do_not_scan_everything(tmp_path):
    stack = Stack(name="infra", tenant="demo", construct=object)
    project = Project(tenants=(Tenant("demo"),), stacks=(stack,))
    with pytest.raises(ValueError, match="filter must not be empty"):
        drift_fleet.scan_fleet(project, tmp_path, tenants=[])
    from arranger_tasks.tf import scan_drift

    with pytest.raises(ValueError, match="Filters must not be empty"):
        scan_drift.body(None, tenants="", config="examples/fleet_drift_project.py")


def test_plan_failure_is_recorded_but_discovery_failure_is_fatal(monkeypatch, tmp_path):
    import subprocess

    stacks = tuple(
        Stack(
            name=name,
            tenant="demo",
            construct=object,
            backend={"local": {"path": "terraform.tfstate"}},
        )
        for name in ("plan-error", "discovery-error")
    )
    project = Project(tenants=(Tenant("demo"),), stacks=stacks)

    def discover(stack, output):
        if stack.name == "discovery-error":
            raise PermissionError("private")
        return True

    def scan(stack, engine, output, timeout):
        raise subprocess.CalledProcessError(1, ["terraform", "plan"])

    monkeypatch.setattr(drift_fleet, "state_exists", discover)
    monkeypatch.setattr(drift_fleet, "scan_drift", scan)
    monkeypatch.delenv("ARRANGER_METADATA_WRITER_URL", raising=False)
    result = drift_fleet.scan_fleet(project, tmp_path)
    assert result["counts"]["error"] == 2
    assert result["fatal_errors"] == 1
    assert {row["stack"]: row["error_stage"] for row in result["stacks"]} == {
        "discovery-error": "discovery",
        "plan-error": "plan",
    }
    assert "private" not in repr(result)
