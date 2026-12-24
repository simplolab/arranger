"""Selective CDK8s service class loading (avoid star-importing every service)."""

from __future__ import annotations

import ast
import importlib
import threading
from pathlib import Path
from typing import Dict, Type

_PACKAGE = "arranger_cdk8s.arranger_services"
_INDEX: Dict[str, str] | None = None
_INDEX_LOCK = threading.Lock()


def clear_class_module_index() -> None:
    """Drop the process-level class→module index (for tests)."""
    global _INDEX
    with _INDEX_LOCK:
        _INDEX = None


def _services_root() -> Path:
    return Path(__file__).resolve().parent


def _module_name_for_path(*, root: Path, path: Path) -> str:
    rel = path.relative_to(root).with_suffix("")
    parts = list(rel.parts)
    if parts[-1] == "__init__":
        parts = parts[:-1]
    if not parts:
        return _PACKAGE

    return ".".join((_PACKAGE, *parts))


def _class_names_in_file(path: Path) -> list[str]:
    try:
        source = path.read_text(encoding="utf-8")
    except OSError:
        return []
    try:
        tree = ast.parse(source, filename=str(path))
    except SyntaxError:
        return []

    return [node.name for node in tree.body if isinstance(node, ast.ClassDef)]


def class_module_index() -> Dict[str, str]:
    """
    Map public class names under ``arranger_services`` to importable module paths.

    Built once per process by AST-scanning ``*.py`` files (no service modules are
    imported while indexing).
    """
    global _INDEX
    if _INDEX is not None:
        return _INDEX

    with _INDEX_LOCK:
        if _INDEX is not None:
            return _INDEX

        root = _services_root()
        index: Dict[str, str] = {}
        for path in sorted(root.rglob("*.py")):
            if path.name == "__init__.py":
                continue
            module_name = _module_name_for_path(root=root, path=path)
            for class_name in _class_names_in_file(path):
                # First definition wins; env-specific subclasses live in the same file.
                if class_name not in index:
                    index[class_name] = module_name

        _INDEX = index

        return _INDEX


def import_class_by_name(class_name: str) -> Type:
    """Import and return a class by exact name (used by package ``__getattr__``)."""
    index = class_module_index()
    if class_name not in index:
        raise AttributeError(f"module '{_PACKAGE}' has no attribute '{class_name}'")
    module = importlib.import_module(index[class_name])

    return getattr(module, class_name)


def resolve_manifest_class(*, class_name: str, environment: str) -> Type:
    """
    Resolve a CDK8s service class the same way ``main.py`` used to via globals():

    1. ``{environment}{class_name}`` if present
    2. else ``{class_name}``
    """
    index = class_module_index()
    candidates = (f"{environment}{class_name}", class_name)
    for candidate in candidates:
        if candidate not in index:
            continue
        module = importlib.import_module(index[candidate])

        return getattr(module, candidate)

    raise ValueError(
        f">> Cannot import CDK8s class for '{class_name}' "
        f"(tried {', '.join(repr(c) for c in candidates)})."
    )


def load_service_class(*, service_name: str, environment: str) -> Type:
    """Load the CDK8s manifest class for a catalog service name + environment."""
    from arranger_cdk8s.registry import valid_services

    catalog = valid_services()
    if service_name not in catalog:
        raise ValueError(
            f">> Unknown service '{service_name}'. "
            f"Not found in BasicService.valid_services()."
        )

    definition = catalog[service_name]
    if not isinstance(definition.construct, str):
        return definition.implementation(environment)
    class_name = definition.construct.rpartition(":")[2]

    return resolve_manifest_class(class_name=class_name, environment=environment)
