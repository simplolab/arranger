"""Kubernetes task subset and the shared generate/apply/diff/delete path."""

import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from invoke import Collection, task

from arranger_automation.sdlc.task_audit import (
    add_audited_task,
    contribute_execution_context,
)
from arranger_core.context import load_project
from arranger_metadata.journal import operation
from .rollout import rollout_manifest, rollout_deployments, rollout_stateful_sets

ACTIONS = ("generate", "apply", "diff", "delete")


@task
def list_services(_ctx, environment=None, config=None):
    """List services in the configuration."""
    project = load_project(config)
    if environment is not None:
        project.environment(environment)
    rows = project.inventory()["services"]
    print(
        json.dumps(
            [
                row
                for row in rows
                if environment is None or row["environment"] == environment
            ],
            indent=2,
        )
    )


def _arranger_app_action(
    task_name,
    action,
    environment,
    services,
    config,
    output,
    patches,
    labels,
    skip_labels,
    kubeconfig_file,
    context,
    approve,
    state_bucket=None,
):
    from arranger_cdk8s.manifests import generate as generate_manifests

    contribute_execution_context(
        {"tool": "cdk8s" if action == "generate" else "kubectl"}
    )

    with operation(
        "deployment", task_name, action=action, environment=environment
    ) as result:
        result["failure_stage"] = "validation"
        if action not in ACTIONS:
            raise ValueError(f"Choose one of {', '.join(ACTIONS)}.")
        if state_bucket and action not in ("apply", "delete"):
            raise ValueError("--state-bucket is supported for apply and delete.")
        if action in ("apply", "delete") and not approve:
            raise ValueError(
                f"k8s.arranger-app.do --action={action} requires --approve."
            )
        project = load_project(config)
        env = project.environment(environment)
        selection = tuple(name.strip() for name in services.split(",") if name.strip())
        names = [
            service.name for service in project.services_for(environment, selection)
        ]
        result.update(tenant=env.tenant, services=names, namespace=env.namespace)
        render_options = {
            "patches": patches,
            "labels": labels,
            "skip_labels": skip_labels,
        }
        if action == "generate":
            result["failure_stage"] = "generation"
            print(
                generate_manifests(
                    project, environment, selection, Path(output), **render_options
                )
            )
            result.pop("failure_stage")
            return

        kubeconfig = validate_target(kubeconfig_file, context)
        result["failure_stage"] = "generation"
        with TemporaryDirectory(prefix="arranger-kubectl-") as stage:
            manifests = generate_manifests(
                project, environment, selection, Path(stage), **render_options
            )
            execute_manifest(
                env,
                names,
                manifests,
                action,
                kubeconfig,
                context,
                result,
                state_bucket=state_bucket,
                service_dir=manifests.parent / environment,
                full_environment=not selection and not labels and not skip_labels,
            )


def validate_target(kubeconfig_file, context):
    if not kubeconfig_file or not context or not context.strip():
        raise ValueError("Pass --kubeconfig-file and --context for Kubernetes actions.")
    kubeconfig = Path(kubeconfig_file).expanduser().resolve(strict=True)
    if not kubeconfig.is_file():
        raise ValueError("The kubeconfig must be a file.")
    return kubeconfig


def execute_manifest(
    target_env,
    names,
    manifests,
    action,
    kubeconfig,
    context,
    result,
    *,
    state_bucket=None,
    service_dir=None,
    full_environment=False,
    **options,
):
    """Run the exact rendered artifact and record only the selected services."""
    environment = target_env.name
    state_manager = None
    if state_bucket:
        if action not in ("apply", "delete"):
            raise ValueError("--state-bucket is supported for apply and delete.")
        from arranger_automation.sdlc.k8s_manifest_state_manager import (
            K8sManifestStateManager,
            manifest_change_payload,
        )

        state_manager = K8sManifestStateManager(
            environment=environment, bucket_name=state_bucket
        )
        paths = (
            [service_dir / f"{name}.k8s.yaml" for name in names]
            if service_dir is not None
            else [manifests]
        )
        paths = [path for path in paths if path.is_file()]
        state_services = (
            "all-services"
            if full_environment
            else ",".join(path.name.removesuffix(".k8s.yaml") for path in paths)
        )
        state_manifest = "\n".join(
            f"---\n# {environment}:{path.name}\n{path.read_text()}" for path in paths
        )
        result["failure_stage"] = "manifest-state-read"
        result.update(
            manifest_change_payload(
                state_manager.manifest_change_since_last_apply(
                    services=state_services, manifest_yaml=state_manifest
                )
            )
        )
    flags = ["--server-side"] if action in ("apply", "diff") else []
    # A different field manager may itself be the cause of live drift.
    # Only the read-only server-side diff may ignore ownership conflicts.
    if action == "diff" and result.get("scan") == "drift":
        flags.append("--force-conflicts")
    args = [
        "kubectl",
        "--kubeconfig",
        str(kubeconfig),
        "--context",
        context,
        "--namespace",
        target_env.namespace,
        action,
        *flags,
        "-f",
        str(manifests),
    ]
    result["failure_stage"] = "kubectl"
    command = subprocess.run(args, **options)
    result["exit_code"] = command.returncode
    result["kubectl_successful"] = command.returncode == 0 or (
        action == "diff" and command.returncode == 1
    )
    if state_manager:
        result["failure_stage"] = "manifest-state-write"
        try:
            save = (
                state_manager.upload_apply_state
                if action == "apply"
                else state_manager.upload_delete_state
            )
            records = save(
                services=state_services,
                manifest_yaml=state_manifest,
                action_successful=command.returncode == 0,
                kubectl_exit_code=command.returncode,
            )
            result["manifest_state"] = [
                {
                    key: record[key]
                    for key in ("key", "service", "checksum")
                    if key in record
                }
                for record in records
            ]
        except Exception:
            if command.returncode:
                command.check_returncode()
            raise
    result["failure_stage"] = "kubectl"
    # The existing Arranger action treats kubectl diff exit 1 as a difference.
    if action == "diff" and command.returncode in (0, 1):
        result["changed"] = command.returncode == 1
    else:
        command.check_returncode()
    result.pop("failure_stage")


@task
def generate(
    _ctx,
    environment,
    services="",
    config=None,
    output="out",
    patches=None,
    labels=None,
    skip_labels=None,
):
    """Generate YAML for all services, a comma-separated selection or one service group."""
    _arranger_app_action(
        "k8s.arranger-app.generate",
        "generate",
        environment,
        services,
        config,
        output,
        patches,
        labels,
        skip_labels,
        None,
        None,
        False,
    )


@task(positional=[])
def do(
    _ctx,
    action,
    environment,
    services="",
    config=None,
    output="out",
    patches=None,
    labels=None,
    skip_labels=None,
    kubeconfig_file=None,
    context=None,
    approve=False,
    state_bucket=None,
):
    """Generate, diff, apply or delete manifests through the same CDK8s renderer."""
    _arranger_app_action(
        "k8s.arranger-app.do",
        action,
        environment,
        services,
        config,
        output,
        patches,
        labels,
        skip_labels,
        kubeconfig_file,
        context,
        approve,
        state_bucket,
    )


@task
def checksum(
    _ctx,
    environment,
    services="",
    config=None,
    patches=None,
    labels=None,
    skip_labels=None,
):
    """Report deterministic per-service manifest checksums without applying."""
    from arranger_automation.sdlc.manifest_checksums import ManifestChecksums
    from arranger_automation.arranger_k8s.workload_images import extract_workload_images
    import yaml
    from arranger_cdk8s.manifests import generate as generate_manifests

    contribute_execution_context({"tool": "cdk8s"})
    project = load_project(config)
    selection = tuple(name.strip() for name in services.split(",") if name.strip())
    selected = project.services_for(environment, selection)
    with operation(
        "deployment",
        "k8s.arranger-app.checksum",
        action="checksum",
        environment=environment,
        tenant=project.environment(environment).tenant,
        services=[item.name for item in selected],
    ) as result:
        with TemporaryDirectory(prefix="arranger-checksum-") as stage:
            generate_manifests(
                project,
                environment,
                selection,
                Path(stage),
                patches=patches,
                labels=labels,
                skip_labels=skip_labels,
            )
            checksums = ManifestChecksums()
            rows = []
            for item in selected:
                path = (
                    Path(stage) / "kubernetes" / environment / (item.name + ".k8s.yaml")
                )
                if not path.exists():
                    continue
                manifest_yaml = path.read_text()
                images = list(
                    dict.fromkeys(
                        image
                        for doc in yaml.safe_load_all(manifest_yaml)
                        if isinstance(doc, dict)
                        for image in extract_workload_images(doc=doc)
                    )
                )
                count, _, resources = checksums.compute_resources(
                    manifest_yaml=manifest_yaml
                )
                rows.append(
                    {
                        "service": item.name,
                        "checksum": checksums.compute_manifest_checksum(
                            manifest_yaml=manifest_yaml
                        ),
                        "images": images,
                        "resources_total": count,
                        "resource_checksums": resources,
                    }
                )
            result["checksums"] = rows
            print(json.dumps(rows, indent=2))


ns = Collection("k8s")
add_audited_task(ns, list_services, namespace="k8s")
add_audited_task(ns, rollout_manifest, namespace="k8s")
add_audited_task(ns, rollout_deployments, namespace="k8s")
add_audited_task(ns, rollout_stateful_sets, namespace="k8s")
app = Collection("arranger-app")
add_audited_task(app, generate, namespace="k8s.arranger-app")
add_audited_task(app, do, namespace="k8s.arranger-app")
add_audited_task(app, checksum, namespace="k8s.arranger-app")
ns.add_collection(app)
