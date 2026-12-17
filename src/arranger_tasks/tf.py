"""Terraform operations on the stack selected from the current configuration."""

import json
from pathlib import Path

from invoke import Collection, task

from arranger_core.context import load_project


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
def synth(_ctx, tenant, stack, config=None, output="out"):
    """Generate Terraform JSON for one registered stack."""
    from arranger_cdktn.lifecycle import synthesize

    print(synthesize(load_project(config).stack(tenant, stack), Path(output)))


def _execute(action, tenant, stack, config, engine, output, approve=False):
    from arranger_cdktn.lifecycle import execute

    execute(
        load_project(config).stack(tenant, stack),
        action,
        engine,
        Path(output),
        approve=approve,
    )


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
    _ctx, tenant, stack, config=None, engine="terraform", output="out", approve=False
):
    """Apply changes to a registered stack with explicit approval."""
    _execute("deploy", tenant, stack, config, engine, output, approve)


@task
def destroy(
    _ctx, tenant, stack, config=None, engine="terraform", output="out", approve=False
):
    """Destroy a registered stack with explicit approval."""
    _execute("destroy", tenant, stack, config, engine, output, approve)


ns = Collection(
    "tf", list_tenants, list_stacks, synth, init, validate, diff, deploy, destroy
)
