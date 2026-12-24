"""Kubernetes task collection, following the original Arranger task layout."""

from arranger_automation.sdlc.task_audit import add_audited_task
from .generate import do, generate, list_services, ns
from .auto_deploy import auto_deploy, changes, scan_drift

__all__ = [
    "do",
    "generate",
    "list_services",
    "ns",
    "changes",
    "auto_deploy",
    "scan_drift",
]

for command in (changes, auto_deploy, scan_drift):
    add_audited_task(ns, command, namespace="k8s")
