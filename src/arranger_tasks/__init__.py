"""Invoke entry points for the installed CLI and the repository checkout."""

from importlib import import_module
import json
import os
import subprocess
import sys

from invoke import Collection, Program, task

from arranger_automation.sdlc.task_audit import add_audited_task
from arranger_core.context import load_project

from . import k8s, tf, layers
from .extensions import TaskCollection, TaskTarget
from .plugins import ProjectPlugin, installed_project

__all__ = ["ProjectPlugin", "TaskCollection", "TaskTarget", "main", "ns"]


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


def _collection(*extensions: Collection):
    tasks = Collection()
    for namespace, command in (
        ("catalog", sync),
        ("ontology", export),
        ("spec", python),
        ("local", autocorrect_black),
    ):
        sub = Collection(namespace)
        add_audited_task(sub, command, namespace=namespace)
        tasks.add_collection(sub)
    for sub in (tf.ns, k8s.ns, layers.ns, *extensions):
        if sub.name in tasks.collections:
            raise ValueError(f"Duplicate task collection {sub.name!r}.")
        tasks.add_collection(sub)
    return tasks


ns = _collection()


def main(*extensions: Collection):
    reference = os.environ.get("ARRANGER_TASKS")
    if not extensions and not reference and not os.getenv("ARRANGER_CONFIG"):
        plugin = installed_project()
        if plugin is not None:
            return plugin.run()
    if reference and not extensions:
        module, delimiter, attribute = reference.partition(":")
        if not module or not delimiter or not attribute:
            raise ValueError("Set ARRANGER_TASKS to a trusted module:collection.")
        extra = getattr(import_module(module), attribute)
        if not isinstance(extra, Collection) or not extra.name:
            raise ValueError("ARRANGER_TASKS must reference a named Invoke collection.")
        extensions = (extra,)
    namespace = _collection(*extensions) if extensions else ns
    Program(namespace=namespace, name="Arranger", binary="arranger").run()
