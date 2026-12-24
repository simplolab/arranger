"""Compare rendered services with the last apply or with the live API server."""

from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
import json
import os
from graphlib import TopologicalSorter
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from invoke import task
from invoke.exceptions import Exit

from arranger_automation.sdlc.manifest_checksums import ManifestChecksums
from arranger_automation.sdlc.task_audit import contribute_execution_context
from arranger_core.context import load_project
from arranger_metadata.journal import operation

from ..selection import csv_names as _csv
from .generate import execute_manifest, validate_target


def _targets(
    project, environment, environments, services, *, from_main=False, live=False
):
    if sum([environment is not None, environments is not None, from_main]) != 1:
        raise ValueError("Choose exactly one environment selection.")
    if from_main:
        envs = [env for env in project.environments if env.auto_deploy_from_main_branch]
    else:
        names = _csv(environments if environments is not None else environment)
        if environment is not None and len(names) != 1:
            raise ValueError("Pass one --environment or use --environments.")
        envs = [project.environment(name) for name in names]
    if not envs:
        raise ValueError("No environments opted into auto-deploy.")
    if live and len(envs) > 1:
        clusters = {t.name: t.cluster for t in project.tenants}
        selected = {clusters[e.tenant] for e in envs}
        if len(selected) != 1 or None in selected:
            raise ValueError("Use one explicit context per physical cluster.")
        if len({e.namespace for e in envs}) != len(envs):
            raise ValueError("Selected environments share a namespace.")
    selection = _csv(services)
    return [(e, project.services_for(e.name, selection)) for e in envs]


def environment_manifest_state(env, paths, bucket, *, full):
    """Compare each selected chart against its own reliable index row."""
    from arranger_automation.sdlc.k8s_manifest_state_manager import (
        K8sManifestStateManager,
    )

    manager = K8sManifestStateManager(environment=env.name, bucket_name=bucket)
    index = manager.get_index_state()
    previous = (
        manager.index_service_checksums(index_payload=index)
        if index is not None
        else {}
    )
    checksums = ManifestChecksums()
    reasons = {}
    for service, path in paths.items():
        checksum = checksums.compute_manifest_checksum(manifest_yaml=path.read_text())
        baseline = previous.get(service)
        if baseline is None:
            reasons[service] = "new"
        elif not manager.index_service_baseline_is_reliable(baseline):
            reasons[service] = "retry"
        elif checksum != baseline["checksum"]:
            reasons[service] = "changed"
    excluded = set(env.auto_deploy_excluded_services)
    return dict(
        index_present=index is not None,
        changed_services=list(reasons),
        reasons=reasons,
        excluded_services=sorted(excluded.intersection(paths)),
        selected_services=[svc for svc in reasons if svc not in excluded],
        removed_services=sorted(previous.keys() - paths.keys()) if full else [],
    )


def _render(project, env, items, root):
    from arranger_cdk8s.manifests import generate

    names = tuple(item.name for item in items)
    generate(project, env.name, names, root)
    return {name: root / "kubernetes" / env.name / f"{name}.k8s.yaml" for name in names}


def _publish(rows):
    print(json.dumps(rows, indent=2))
    if any(row.get("error_type") for row in rows):
        raise Exit("Some Kubernetes operations failed.", code=1)


def _scope(env, names):
    return dict(
        environment=env.name,
        tenant=env.tenant,
        namespace=env.namespace,
        services=list(names),
    )


def _compare(
    task_name,
    config,
    environment,
    environments,
    services,
    state_bucket,
    *,
    from_main=False,
    approve=False,
    kubeconfig_file=None,
    context=None,
):
    if not state_bucket or not state_bucket.strip():
        raise ValueError("Pass --state-bucket for the manifest index.")
    target = validate_target(kubeconfig_file, context) if approve else None
    contribute_execution_context({"tool": "kubectl" if approve else "cdk8s"})
    project = load_project(config)
    targets = _targets(
        project, environment, environments, services, from_main=from_main, live=approve
    )
    rows = []
    with TemporaryDirectory(prefix="arranger-changes-") as stage:
        for env, items in targets:
            row = {"environment": env.name, "applied_services": []}
            rows.append(row)
            event = {}
            try:
                with operation(
                    "deployment",
                    task_name,
                    action="diff",
                    **_scope(env, (s.name for s in items)),
                ) as event:
                    event["failure_stage"] = "generation"
                    paths = _render(project, env, items, Path(stage))
                    event["failure_stage"] = "manifest-state-read"
                    plan = environment_manifest_state(
                        env,
                        paths,
                        state_bucket,
                        full=services is None or _csv(services) == ("all-services",),
                    )
                    event.update(
                        plan,
                        changed=bool(
                            plan["changed_services"] or plan["removed_services"]
                        ),
                    )
                    event.pop("failure_stage")
                    row.update(plan)
                if not approve:
                    continue
                # Preserve dependency order without expanding an explicit selection.
                order = TopologicalSorter({s.name: s.dependencies for s in items})
                for name in order.static_order():
                    if name not in plan["selected_services"]:
                        continue
                    row["failed_service"] = name
                    with operation(
                        "deployment", task_name, action="apply", **_scope(env, [name])
                    ) as event:
                        execute_manifest(
                            env,
                            [name],
                            paths[name],
                            "apply",
                            target,
                            context,
                            event,
                            state_bucket=state_bucket,
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL,
                        )
                        row["applied_services"].append(name)
                    row.pop("failed_service")
            except Exception as exc:
                row["error_type"] = type(exc).__name__
                if isinstance(exc, subprocess.CalledProcessError):
                    row["exit_code"] = exc.returncode
                row["failure_stage"] = event.get("failure_stage", "comparison")
    _publish(rows)


@task(positional=[])
def changes(
    _ctx, state_bucket, environment=None, environments=None, services=None, config=None
):
    """Compare selected environments with the last recorded apply without cluster access."""
    _compare("k8s.changes", config, environment, environments, services, state_bucket)


@task(positional=[])
def auto_deploy(
    _ctx,
    state_bucket,
    environment=None,
    environments=None,
    services=None,
    config=None,
    from_main=False,
    approve=False,
    kubeconfig_file=None,
    context=None,
):
    """Preview changed services. Pass --approve and an explicit target to apply them."""
    _compare(
        "k8s.auto-deploy",
        config,
        environment,
        environments,
        services,
        state_bucket,
        from_main=from_main,
        approve=approve,
        kubeconfig_file=kubeconfig_file,
        context=context,
    )


def _scan_service(env, name, path, target, context, timeout):
    row = dict(environment=env.name, service=name)
    try:
        with operation(
            "deployment",
            "k8s.scan-drift",
            action="diff",
            scan="drift",
            **_scope(env, [name]),
        ) as event:
            event["drift_status"] = "error"
            execute_manifest(
                env,
                [name],
                path,
                "diff",
                target,
                context,
                event,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=timeout,
                env={
                    k: v for k, v in os.environ.items() if k != "KUBECTL_EXTERNAL_DIFF"
                },
            )
            row["status"] = event["drift_status"] = (
                "drift" if event["changed"] else "clean"
            )
    except Exception as exc:
        row.update(
            status="error",
            error_type=type(exc).__name__,
            exit_code=getattr(exc, "returncode", None),
        )
    return row


@task(positional=[])
def scan_drift(
    _ctx,
    kubeconfig_file,
    context,
    environment=None,
    environments=None,
    services=None,
    config=None,
    timeout=90,
    workers=4,
):
    """Run a server-side diff for each selected service on one physical cluster."""
    if timeout <= 0 or workers < 1:
        raise ValueError("Use positive values for --timeout and --workers.")
    target = validate_target(kubeconfig_file, context)
    contribute_execution_context({"tool": "kubectl"})
    project = load_project(config)
    targets = _targets(project, environment, environments, services, live=True)
    rows = []
    with (
        TemporaryDirectory(prefix="arranger-k8s-scan-") as stage,
        ThreadPoolExecutor(max_workers=workers) as pool,
    ):
        for env, items in targets:
            # Keep JSII rendering serial. Only the independent diffs run in parallel.
            try:
                with operation(
                    "deployment",
                    "k8s.scan-drift",
                    action="generate",
                    **_scope(env, (s.name for s in items)),
                ) as event:
                    event["failure_stage"] = "generation"
                    paths = _render(project, env, items, Path(stage))
                    event.pop("failure_stage")
            except Exception as exc:
                rows.append(
                    dict(
                        environment=env.name,
                        status="error",
                        failure_stage="generation",
                        error_type=type(exc).__name__,
                    )
                )
                continue
            jobs = [
                pool.submit(
                    copy_context().run,
                    _scan_service,
                    env,
                    name,
                    path,
                    target,
                    context,
                    timeout,
                )
                for name, path in paths.items()
            ]
            rows.extend(job.result() for job in jobs)
    _publish(rows)
