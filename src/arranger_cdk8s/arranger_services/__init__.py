"""Arranger Kubernetes service generators, loaded on demand."""

from ._service_loader import (
    clear_class_module_index,
    import_class_by_name,
    load_service_class,
    resolve_manifest_class,
)

__all__ = [
    "clear_class_module_index",
    "import_class_by_name",
    "load_service_class",
    "resolve_manifest_class",
]


def __getattr__(name: str):
    return import_class_by_name(name)
