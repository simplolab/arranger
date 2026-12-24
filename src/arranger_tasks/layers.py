"""Explicit, dependency-aware deployment across Terraform and Kubernetes."""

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
from arranger_core.layers import layer_plan
from arranger_metadata.journal import operation

from .k8s.generate import execute_manifest, validate_target
from .selection import csv_names


def _plan(project, environment, environments, services):
    if (environment is None) == (environments is None):
        raise ValueError("Choose --environment or --environments.")
    names = csv_names(environment if environment is not None else environments)
    if environment is not None and len(names) != 1:
        raise ValueError("Use --environments for more than one environment.")
    if services is None:
        raise ValueError("Select --services explicitly, or pass all-services.")
    return layer_plan(project, names, csv_names(services))


@task(positional=[])
def order(_ctx, environment=None, environments=None, services=None, config=None):
    """Show the Terraform and service prerequisites without accessing a cluster."""
    project = load_project(config)
    plan = _plan(project, environment, environments, services)
    print(json.dumps(list(plan.steps(project)), indent=2))


def _kubectl(path, context, namespace=None):
    args = ["kubectl", "--kubeconfig", str(path), "--context", context]
    if namespace:
        args.extend(["--namespace", namespace])
    return args


def _wait(check, path, context, tenant, *, env=None, service=None, stack=None):
    namespace = env.namespace if env else check.namespace
    resource = f"{check.resource}/{check.name or service}"
    command = (
        ["rollout", "status", resource]
        if check.condition == "rollout"
        else ["wait", f"--for=condition={check.condition}", resource]
    )
    target = (
        {"environment": env.name, "services": [service]} if env else {"stack": stack}
    )
    with operation(
        "tool",
        "layers.deploy",
        tool="kubectl",
        action="wait",
        read_only=True,
        tenant=tenant,
        namespace=namespace,
        resource=resource,
        condition=check.condition,
        **target,
    ):
        subprocess.run(
            [
                *_kubectl(path, context, namespace),
                *command,
                f"--timeout={check.timeout}s",
            ],
            check=True,
            timeout=check.timeout + 15,
        )


def _namespace(env, path, context):
    with operation(
        "tool",
        "layers.deploy",
        tool="kubectl",
        action="namespace",
        read_only=False,
        tenant=env.tenant,
        environment=env.name,
        namespace=env.namespace,
    ):
        subprocess.run(
            [*_kubectl(path, context), "apply", "--server-side", "-f", "-"],
            check=True,
            input=json.dumps(
                {
                    "apiVersion": "v1",
                    "kind": "Namespace",
                    "metadata": {"name": env.namespace},
                }
            ),
            text=True,
        )


def _target(plan, output, kubeconfig_file, context):
    from arranger_cdktn.lifecycle import stack_directory

    sources = [s for s in plan.stacks if hasattr(s.construct, "kubernetes_target")]
    if not sources:
        return validate_target(kubeconfig_file, context), context, None
    if len(sources) != 1 or kubeconfig_file is not None or context is not None:
        raise ValueError(
            "A stack-managed Kubernetes target must be unique and cannot be overridden."
        )
    source = sources[0]
    path, selected = source.construct.kubernetes_target(
        source, stack_directory(source, output)
    )
    if any(s.provides for s in plan.stacks[: plan.stacks.index(source)]):
        raise ValueError("The cluster must precede its operator stacks.")
    return path, selected, source


@task(positional=[])
def deploy(
    _ctx,
    environment=None,
    environments=None,
    services=None,
    config=None,
    output="out",
    engine="terraform",
    kubeconfig_file=None,
    context=None,
    create_namespaces=False,
    approve=False,
    state_bucket=None,
):
    """Apply the selected layers in order and wait for declared readiness checks."""
    from arranger_cdk8s.manifests import generate
    from arranger_cdktn.lifecycle import check_distinct_states, execute

    if not approve:
        raise ValueError("layers.deploy requires --approve.")
    project = load_project(config)
    plan = _plan(project, environment, environments, services)
    output = Path(output)
    check_distinct_states(plan.stacks, output)
    path, context, source = _target(plan, output, kubeconfig_file, context)
    contribute_execution_context({"tool": "layers"})
    with TemporaryDirectory(prefix="arranger-layers-") as stage:
        # Validate all selected charts and their resource ownership before the first apply.
        for name in dict.fromkeys(item.environment for item in plan.services):
            names = tuple(s.name for s in plan.services if s.environment == name)
            with operation(
                "deployment",
                "layers.deploy",
                action="generate",
                tenant=plan.tenant,
                environment=name,
                services=list(names),
            ):
                generate(project, name, names, Path(stage))
        for stack in plan.stacks:
            print(f"Terraform {stack.tenant}/{stack.name}", flush=True)
            with operation(
                "terraform",
                "layers.deploy",
                action="deploy",
                tenant=plan.tenant,
                stack=stack.name,
                engine=engine,
            ) as event:
                event.update(
                    execute(stack, "deploy", engine, output, approve=approve) or {}
                )
                if stack is source:
                    path = validate_target(path, context)
                    stack.construct.validate_kubernetes_target(path, context)
            for checks in stack.provides.values():
                for check in checks:
                    _wait(check, path, context, plan.tenant, stack=stack.name)
        ensured = set()
        for item in plan.services:
            env = project.environment(item.environment)
            if create_namespaces and env.name not in ensured:
                _namespace(env, path, context)
                ensured.add(env.name)
            print(f"Kubernetes {env.name}/{item.name}", flush=True)
            manifest = Path(stage) / "kubernetes" / env.name / f"{item.name}.k8s.yaml"
            with operation(
                "deployment",
                "layers.deploy",
                action="apply",
                environment=env.name,
                namespace=env.namespace,
                tenant=env.tenant,
                services=[item.name],
            ) as event:
                execute_manifest(
                    env,
                    [item.name],
                    manifest,
                    "apply",
                    path,
                    context,
                    event,
                    state_bucket=state_bucket,
                )
            for check in item.readiness:
                _wait(check, path, context, env.tenant, env=env, service=item.name)


ns = Collection("layers")
for command in (order, deploy):
    add_audited_task(ns, command, namespace="layers")
