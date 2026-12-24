"""Terraform operations on the stack selected from the current configuration."""

import json
from pathlib import Path

from invoke import Collection, task

from arranger_automation.sdlc.task_audit import (
    add_audited_task,
    contribute_execution_context,
)
from arranger_core.context import load_project
from arranger_metadata.journal import operation


@task
def list_tenants(_ctx, config=None):
    """List tenants in the configuration."""
    print(json.dumps(load_project(config).inventory()["tenants"], indent=2))


@task
def list_stacks(_ctx, tenant=None, config=None):
    """List registered Terraform stacks, optionally for one tenant."""
    project = load_project(config)
    if tenant is not None and tenant not in {item.name for item in project.tenants}:
        raise ValueError(f"Unknown tenant {tenant!r}.")
    rows = project.inventory()["stacks"]
    print(
        json.dumps(
            [row for row in rows if tenant is None or row["tenant"] == tenant], indent=2
        )
    )


@task
def order(_ctx, tenant, stack, config=None):
    """Show the deployment order for a stack and its prerequisites."""
    stacks = load_project(config).stack_order(tenant, stack)
    print(json.dumps([item.name for item in stacks]))


@task
def synth(_ctx, tenant, stack, config=None, output="out"):
    """Generate Terraform JSON for one registered stack."""
    from arranger_cdktn.lifecycle import synthesize

    contribute_execution_context({"tool": "cdktn"})
    selected = load_project(config).stack(tenant, stack)
    with operation("terraform", "tf.synth", action="synth", tenant=tenant, stack=stack):
        print(synthesize(selected, Path(output)))


def _execute(
    action,
    tenant,
    stack,
    config,
    engine,
    output,
    approve=False,
    with_dependencies=False,
):
    from arranger_cdktn.lifecycle import check_distinct_states, execute

    if engine in ("terraform", "tofu"):
        contribute_execution_context({"tool": engine})

    project = load_project(config)
    stacks = (
        project.stack_order(tenant, stack)
        if with_dependencies
        else (project.stack(tenant, stack),)
    )
    if with_dependencies:
        check_distinct_states(stacks, Path(output))
    for selected in stacks:
        if with_dependencies:
            print(f"{action} {tenant}/{selected.name}", flush=True)
        with operation(
            "terraform",
            f"tf.{action}",
            action=action,
            tenant=tenant,
            stack=selected.name,
            engine=engine,
        ) as payload:
            result = execute(selected, action, engine, Path(output), approve=approve)
            if result is not None:
                payload.update(result)


@task
def init(_ctx, tenant, stack, config=None, engine="terraform", output="out"):
    """Initialize the selected stack's Terraform backend."""
    _execute("init", tenant, stack, config, engine, output)


@task
def validate(_ctx, tenant, stack, config=None, engine="terraform", output="out"):
    """Validate the selected stack's synthesized Terraform configuration."""
    _execute("validate", tenant, stack, config, engine, output)


@task
def diff(_ctx, tenant, stack, config=None, engine="terraform", output="out"):
    """Plan changes for a registered stack."""
    _execute("diff", tenant, stack, config, engine, output)


@task
def deploy(
    _ctx,
    tenant,
    stack,
    config=None,
    engine="terraform",
    output="out",
    approve=False,
    with_dependencies=False,
):
    """Apply a stack, optionally applying its prerequisites first."""
    _execute(
        "deploy", tenant, stack, config, engine, output, approve, with_dependencies
    )


@task
def destroy(
    _ctx, tenant, stack, config=None, engine="terraform", output="out", approve=False
):
    """Destroy a registered stack with explicit approval."""
    _execute("destroy", tenant, stack, config, engine, output, approve)


@task
def scan_drift(
    _ctx,
    tenant=None,
    stack=None,
    tenants=None,
    stacks=None,
    config=None,
    engine="terraform",
    output="out",
    timeout=1800,
    workers=4,
    shard_index=None,
    shard_count=None,
):
    """Scan configured stacks with state for drift, optionally filtering or sharding."""
    from invoke.exceptions import Exit
    from arranger_cdktn.drift_fleet import scan_fleet

    if (tenant is not None and tenants is not None) or (
        stack is not None and stacks is not None
    ):
        raise ValueError("Use either singular or plural tenant/stack filters.")

    def parse(value):
        if value is None:
            return None
        values = [part.strip() for part in value.split(",") if part.strip()]
        if not values:
            raise ValueError("Filters must not be empty.")
        return values

    contribute_execution_context({"tool": engine})
    summary = scan_fleet(
        load_project(config),
        Path(output),
        tenants=parse(tenants if tenants is not None else tenant),
        stacks=parse(stacks if stacks is not None else stack),
        engine=engine,
        timeout=timeout,
        workers=workers,
        shard_index=shard_index,
        shard_count=shard_count,
    )
    print(json.dumps(summary, indent=2))
    if summary["fatal_errors"]:
        raise Exit(
            "Some stacks could not be discovered or synthesized; see the result above.",
            code=1,
        )


ns = Collection("tf")
for command in (
    list_tenants,
    list_stacks,
    order,
    synth,
    init,
    validate,
    diff,
    deploy,
    destroy,
    scan_drift,
):
    add_audited_task(ns, command, namespace="tf")
