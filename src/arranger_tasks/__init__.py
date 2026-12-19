"""Invoke entry points for the installed CLI and the repository checkout."""

import json
import subprocess
import sys

from invoke import Collection, Program, task

from arranger_core.context import load_project

from . import k8s, tf


@task
def export(_ctx, config=None):
    """Describe the configured infrastructure as JSON."""
    print(json.dumps(load_project(config).inventory(), indent=2))


@task
def sync(_ctx, config=None):
    """Sync the selected project into the PostgreSQL catalog for View."""
    from arranger_metadata.catalog import sync_catalog

    print(json.dumps(sync_catalog(load_project(config)), indent=2))


@task
def python(_ctx):
    """Run core regression tests from the repository root."""
    subprocess.run([sys.executable, "-m", "pytest"], check=True)


@task
def autocorrect_black(_ctx):
    """Format Python sources from the repository root."""
    subprocess.run(
        [sys.executable, "-m", "black", "src", "tasks", "tests", "examples"], check=True
    )


ns = Collection()
ns.add_collection(Collection("catalog", sync))
ns.add_collection(tf.ns)
ns.add_collection(k8s.ns)
ns.add_collection(Collection("ontology", export))
ns.add_collection(Collection("spec", python))
ns.add_collection(Collection("local", autocorrect_black))


def main():
    Program(namespace=ns, name="Arranger", binary="arranger").run()
