"""Terraform operations on the stack selected from the current configuration."""

import json
from pathlib import Path

from invoke import Collection, task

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
        ):
            execute(selected, action, engine, Path(output), approve=approve)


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


ns = Collection(
    "tf", list_tenants, list_stacks, order, synth, init, validate, diff, deploy, destroy
)
