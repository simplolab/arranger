"""Restart workload controllers named in a manifest, in one configured environment."""

from pathlib import Path
import re
import subprocess

from invoke import task
import yaml

from arranger_automation.sdlc.task_audit import contribute_execution_context
from arranger_core.context import load_project
from arranger_metadata.journal import operation

_NAME = re.compile(r"[a-z0-9](?:[-a-z0-9.]*[a-z0-9])?\Z")
_KINDS = {"Deployment": "deployment", "StatefulSet": "statefulset"}


@task
def rollout_manifest(
    _ctx,
    manifests_file,
    environment,
    kubeconfig_file,
    context,
    resource_type=None,
    timeout=600,
    config=None,
    approve=False,
):
    """Restart and wait for Deployment/StatefulSet resources from a manifest."""
    contribute_execution_context({"tool": "kubectl"})
    with operation(
        "deployment",
        "k8s.rollout-manifest",
        action="rollout",
        environment=environment,
    ) as result:
        if not approve:
            raise ValueError("k8s.rollout-manifest requires --approve.")
        if resource_type and resource_type not in _KINDS:
            raise ValueError("resource-type must be Deployment or StatefulSet.")
        if timeout <= 0 or not context.strip():
            raise ValueError(
                "A positive timeout and explicit Kubernetes context are required."
            )
        project = load_project(config)
        env = project.environment(environment)
        kubeconfig = Path(kubeconfig_file).expanduser().resolve(strict=True)
        if not kubeconfig.is_file():
            raise ValueError("The kubeconfig must be a file.")
        resources = []
        documents = yaml.safe_load_all(Path(manifests_file).read_text())
        for doc in documents:
            if not isinstance(doc, dict):
                continue
            kind = doc.get("kind")
            if kind not in _KINDS or (resource_type and kind != resource_type):
                continue
            meta = doc.get("metadata") or {}
            name = meta.get("name")
            if not isinstance(name, str) or not _NAME.fullmatch(name):
                raise ValueError(f"Invalid {kind} name {name!r}.")
            if meta.get("namespace", env.namespace) != env.namespace:
                raise ValueError(f"{kind}/{name} belongs to a different namespace.")
            ref = f"{_KINDS[kind]}/{name}"
            if ref not in resources:
                resources.append(ref)
        result.update(tenant=env.tenant, namespace=env.namespace, resources=resources)
        prefix = [
            "kubectl",
            "--kubeconfig",
            str(kubeconfig),
            "--context",
            context,
            "--namespace",
            env.namespace,
        ]
        for ref in resources:
            subprocess.run([*prefix, "rollout", "restart", ref], check=True)
        for ref in resources:
            subprocess.run(
                [*prefix, "rollout", "status", ref, f"--timeout={timeout}s"], check=True
            )


@task
def rollout_deployments(
    ctx,
    manifests_file,
    environment,
    kubeconfig_file,
    context,
    timeout=600,
    config=None,
    approve=False,
):
    """Restart Deployments listed in the manifest."""
    rollout_manifest.body(
        ctx,
        manifests_file,
        environment,
        kubeconfig_file,
        context,
        resource_type="Deployment",
        timeout=timeout,
        config=config,
        approve=approve,
    )


@task
def rollout_stateful_sets(
    ctx,
    manifests_file,
    environment,
    kubeconfig_file,
    context,
    timeout=600,
    config=None,
    approve=False,
):
    """Restart StatefulSets listed in the manifest."""
    rollout_manifest.body(
        ctx,
        manifests_file,
        environment,
        kubeconfig_file,
        context,
        resource_type="StatefulSet",
        timeout=timeout,
        config=config,
        approve=approve,
    )
