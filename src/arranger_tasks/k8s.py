"""Kubernetes discovery and local manifest generation."""

import json
from pathlib import Path

from invoke import Collection, task

from arranger_core.context import load_project
from arranger_metadata.journal import operation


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


@task
def generate(_ctx, environment, services="", config=None, output="out"):
    """Generate YAML for all services, a comma-separated list or one service group."""
    from arranger_cdk8s.manifests import generate as generate_manifests

    selection = tuple(name.strip() for name in services.split(",") if name.strip())
    project = load_project(config)
    env = project.environment(environment)
    names = [service.name for service in project.services_for(environment, selection)]
    with operation(
        "deployment",
        "k8s.arranger-app.generate",
        action="generate",
        tenant=env.tenant,
        environment=environment,
        services=names,
    ):
        print(generate_manifests(project, environment, selection, Path(output)))


ns = Collection("k8s", list_services)
ns.add_collection(Collection("arranger-app", generate))
