"""Discover deployed stacks and scan them using Arranger's drift contract."""

from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
from dataclasses import asdict, dataclass
from pathlib import Path
import os
import re
import time
import threading
from uuid import uuid4

from arranger_cdktn.lifecycle import (
    StackSynthError,
    _state_config,
    scan_drift,
    stack_directory,
)
from arranger_globals.terraform_drift import resolve_drift_shard, shard_tenants
from arranger_metadata.journal import operation


@dataclass(frozen=True)
class StackScanResult:
    tenant: str
    stack: str
    status: str
    infra_drift: bool = False
    pending_changes: bool = False
    infra_drift_resources: int = 0
    pending_change_resources: int = 0
    duration_seconds: float = 0
    error_type: str | None = None
    error_stage: str | None = None
    error: str | None = None
    skip_reason: str | None = None
    deployed_git_ref: str | None = None
    drifted_resources: tuple[str, ...] = ()
    changed_resources: tuple[str, ...] = ()


def _state_location(stack, output: Path):
    directory = stack_directory(stack, output)
    state = _state_config(stack.backend, directory)
    backend, config = state["backend"], state["config"]
    workspace = os.getenv("TF_WORKSPACE")
    if not workspace:
        selected_workspace = directory / ".terraform" / "environment"
        try:
            workspace = selected_workspace.read_text().strip() or "default"
        except FileNotFoundError:
            workspace = "default"
    if not re.fullmatch(r"[A-Za-z0-9_-]+", workspace):
        raise ValueError("Invalid Terraform workspace name.")
    if backend == "local":
        path = Path(config["path"])
        if workspace != "default":
            workspace_dir = Path(config.get("workspace_dir", "terraform.tfstate.d"))
            path = directory / workspace_dir / workspace / "terraform.tfstate"
        return backend, config, workspace, path.resolve()
    return backend, config, workspace, None


def state_exists(stack, output: Path) -> bool:
    """Check a configured backend without creating a state or reading its contents."""
    backend, config, workspace, path = _state_location(stack, output)
    if backend == "local":
        try:
            path.stat()
            return True
        except FileNotFoundError:
            return False
    if backend != "s3":
        raise ValueError(f"State discovery does not support backend {backend!r}.")

    supported = {
        "bucket",
        "key",
        "region",
        "profile",
        "workspace_key_prefix",
        "encrypt",
        "kms_key_id",
        "dynamodb_table",
        "use_lockfile",
        "endpoints",
        "skip_credentials_validation",
        "skip_region_validation",
        "skip_requesting_account_id",
        "skip_metadata_api_check",
        "skip_s3_checksum",
        "use_path_style",
        "force_path_style",
    }
    unknown = set(config) - supported
    if unknown:
        raise ValueError(
            "Unsupported S3 backend settings for state discovery: "
            + ", ".join(sorted(unknown))
        )
    bucket, key = config.get("bucket"), config.get("key")
    if not isinstance(bucket, str) or not bucket or not isinstance(key, str) or not key:
        raise ValueError("S3 state discovery needs a literal bucket and key.")
    if "${" in bucket or "${" in key:
        raise ValueError("S3 state discovery needs a literal bucket and key.")
    if workspace != "default":
        key = f'{config.get("workspace_key_prefix", "env:")}/{workspace}/{key}'
    import boto3
    from botocore.exceptions import ClientError
    from botocore.config import Config

    endpoints = config.get("endpoints") or {}
    if not isinstance(endpoints, dict) or set(endpoints) - {"s3"}:
        raise ValueError("Unsupported S3 endpoints for state discovery.")
    kwargs = {"region_name": config.get("region"), "endpoint_url": endpoints.get("s3")}
    if config.get("use_path_style") or config.get("force_path_style"):
        kwargs["config"] = Config(s3={"addressing_style": "path"})
    session = boto3.Session(profile_name=config.get("profile"))
    client = session.client("s3", **kwargs)
    try:
        client.head_object(Bucket=bucket, Key=key)
    except ClientError as error:
        code = str(error.response.get("Error", {}).get("Code", ""))
        status = error.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
        if code in {"404", "NoSuchKey", "NotFound"} or (not code and status == 404):
            return False
        raise
    return True


def scan_fleet(
    project,
    output: Path,
    *,
    tenants=None,
    stacks=None,
    engine="terraform",
    workers=4,
    timeout=1800,
    shard_index=None,
    shard_count=None,
):
    if os.getenv("TF_DATA_DIR"):
        raise ValueError(
            "Unset TF_DATA_DIR for multi-stack scans; each stack needs its own Terraform data directory."
        )
    if engine not in ("terraform", "tofu"):
        raise ValueError("Choose terraform or tofu as the Terraform engine.")
    if workers < 1:
        raise ValueError("workers must be at least one.")
    if timeout < 1:
        raise ValueError("timeout must be positive.")
    known_tenants = {tenant.name for tenant in project.tenants}
    if tenants is not None and not tenants:
        raise ValueError("Tenant filter must not be empty.")
    if stacks is not None and not stacks:
        raise ValueError("Stack filter must not be empty.")
    requested_tenants = set(known_tenants if tenants is None else tenants)
    if requested_tenants - known_tenants:
        raise ValueError(
            "Unknown tenants: " + ", ".join(sorted(requested_tenants - known_tenants))
        )
    known_stacks = {
        stack.name for stack in project.stacks if stack.tenant in requested_tenants
    }
    requested_stacks = set(known_stacks if stacks is None else stacks)
    if requested_stacks - known_stacks:
        raise ValueError(
            "Unknown stacks: " + ", ".join(sorted(requested_stacks - known_stacks))
        )
    shard_index, shard_count = resolve_drift_shard(
        shard_index=shard_index, shard_count=shard_count
    )
    counts = {
        name: sum(stack.tenant == name for stack in project.stacks)
        for name in requested_tenants
    }
    selected_tenants = set(
        shard_tenants(
            sorted(requested_tenants),
            shard_index=shard_index,
            shard_count=shard_count,
            stack_counts=counts,
        )
    )
    candidates = sorted(
        (
            stack
            for stack in project.stacks
            if stack.tenant in requested_tenants and stack.name in requested_stacks
        ),
        key=lambda stack: (stack.tenant, stack.name),
    )
    seen_states = []
    for stack in candidates:
        backend, config, workspace, path = _state_location(stack, output)
        if backend == "local":
            identity = ("local", str(path))
        elif backend == "s3":
            endpoints = config.get("endpoints") or {}
            endpoint = endpoints.get("s3") if isinstance(endpoints, dict) else None
            key = config.get("key")
            if workspace != "default":
                key = f'{config.get("workspace_key_prefix", "env:")}/{workspace}/{key}'
            identity = ("s3", endpoint, config.get("bucket"), key)
        else:
            continue
        for previous, other in seen_states:
            if identity == previous:
                raise ValueError(
                    f"Stacks {other.tenant}/{other.name} and {stack.tenant}/{stack.name} "
                    "share a Terraform state."
                )
        seen_states.append((identity, stack))
    selected = [stack for stack in candidates if stack.tenant in selected_tenants]
    scope = "targeted" if tenants or stacks else "fleet"
    run_id = os.getenv("ARRANGER_RUN_ID") or uuid4().hex
    delivery_lock = threading.Lock()
    undelivered_events = 0

    def observe_delivery(delivery):
        nonlocal undelivered_events
        if not delivery.delivered:
            with delivery_lock:
                undelivered_events += 1

    def scan_one(stack):
        started = time.monotonic()
        attrs = dict(
            action="diff",
            scan="drift",
            scan_scope=scope,
            tenant=stack.tenant,
            stack=stack.name,
            engine=engine,
            shard_index=shard_index,
            shard_count=shard_count,
        )
        stage = "discovery"
        try:
            with operation(
                "terraform",
                "tf.scan-drift",
                correlation_id=run_id,
                delivery_observer=observe_delivery,
                **attrs,
            ) as payload:
                try:
                    if not state_exists(stack, output):
                        payload.update(
                            scan_status="skipped", skip_reason="No Terraform state."
                        )
                        return StackScanResult(
                            stack.tenant,
                            stack.name,
                            "skipped",
                            skip_reason="No Terraform state.",
                        )
                    stage = "plan"
                    result = scan_drift(stack, engine, output, timeout=timeout)
                    result["scan_scope"] = scope
                    result["duration_seconds"] = round(time.monotonic() - started, 3)
                    payload.update(result)
                    return StackScanResult(
                        stack.tenant,
                        stack.name,
                        result["scan_status"],
                        infra_drift=result["infra_drift"],
                        pending_changes=result["pending_changes"],
                        infra_drift_resources=result["infra_drift_resources"],
                        pending_change_resources=result["pending_change_resources"],
                        duration_seconds=result["duration_seconds"],
                        drifted_resources=tuple(result["drifted_resources"]),
                        changed_resources=tuple(result["changed_resources"]),
                        deployed_git_ref=result.get("deployed_git_ref"),
                    )
                except Exception as error:
                    stage = "synthesis" if isinstance(error, StackSynthError) else stage
                    payload.update(
                        scan_status="error",
                        error_type=type(error).__name__,
                        error_stage=stage,
                        error=f"{stage} failed ({type(error).__name__})",
                        duration_seconds=round(time.monotonic() - started, 3),
                    )
                    raise
        except Exception as error:
            return StackScanResult(
                stack.tenant,
                stack.name,
                "error",
                error_type=type(error).__name__,
                error_stage=stage,
                error=f"{stage} failed ({type(error).__name__})",
                duration_seconds=round(time.monotonic() - started, 3),
            )

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [
            pool.submit(copy_context().run, scan_one, stack) for stack in selected
        ]
        results = [future.result() for future in futures]
    snapshot = None
    snapshot_error = None
    if (
        scope == "fleet"
        and results
        and undelivered_events == 0
        and os.getenv("ARRANGER_METADATA_WRITER_URL")
    ):
        try:
            from arranger_automation.sdlc.postgres_operation_event_store import (
                PostgresOperationEventStore,
            )

            snapshot = PostgresOperationEventStore().capture_findings_nightly(
                run_id=run_id,
                findings_drift=sum(
                    result.status in ("drift", "error") for result in results
                ),
                aggregate_run=shard_count > 1,
            )
        except Exception as error:
            snapshot_error = type(error).__name__
    return {
        "findings_snapshot": snapshot,
        "findings_snapshot_error": snapshot_error,
        "run_id": run_id,
        "scope": scope,
        "event_journal_available": bool(os.getenv("ARRANGER_METADATA_WRITER_URL")),
        "undelivered_events": undelivered_events,
        "shard_index": shard_index,
        "shard_count": shard_count,
        "counts": {
            status: sum(r.status == status for r in results)
            for status in ("clean", "drift", "error", "skipped")
        },
        "fatal_errors": sum(
            r.error_stage in ("discovery", "synthesis") for r in results
        ),
        "infra_drift": sum(r.infra_drift for r in results),
        "pending_changes": sum(r.pending_changes for r in results),
        "stacks": [asdict(r) for r in results],
    }
