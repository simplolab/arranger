"""The shared configuration used by task discovery, generation and inventory."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from graphlib import CycleError, TopologicalSorter
from importlib import import_module
import os
from pathlib import Path
import re
from runpy import run_path
import sys
from typing import Any, TypeVar

NAME = re.compile(r"[a-z][a-z0-9-]{0,62}")
Declaration = TypeVar("Declaration", "Stack", "Service")


def check_name(value: str) -> None:
    if not NAME.fullmatch(value):
        raise ValueError(
            f"Invalid name {value!r}. Use 1–63 lowercase letters, digits or hyphens, starting with a letter."
        )


@dataclass(frozen=True)
class Tenant:
    name: str
    description: str = ""

    def __post_init__(self):
        check_name(self.name)


@dataclass(frozen=True)
class Environment:
    name: str
    tenant: str
    namespace: str
    labels: dict[str, str] = field(default_factory=dict)

    def __post_init__(self):
        for name in (self.name, self.tenant, self.namespace):
            check_name(name)


@dataclass(frozen=True)
class Stack:
    name: str
    tenant: str
    construct: type
    parameters: dict[str, Any] = field(default_factory=dict)
    dependencies: tuple[str, ...] = ()
    prevent_destroy: bool = False
    backend: dict[str, dict[str, Any]] = field(default_factory=dict)

    def __post_init__(self):
        for name in (self.name, self.tenant):
            check_name(name)


@dataclass(frozen=True)
class Service:
    name: str
    environment: str
    construct: type
    parameters: dict[str, Any] = field(default_factory=dict)
    dependencies: tuple[str, ...] = ()

    def __post_init__(self):
        for name in (self.name, self.environment):
            check_name(name)


def index_by_name(items):
    result = {}
    for item in items:
        if item.name in result:
            raise ValueError(f"Duplicate {type(item).__name__.lower()} {item.name!r}.")
        result[item.name] = item
    return result


def group_by_scope(items: tuple[Declaration, ...], scope: str, scopes):
    groups = defaultdict(list)
    for item in items:
        key = getattr(item, scope)
        if key not in scopes:
            raise ValueError(f"Unknown {scope} {key!r} for {item.name!r}.")
        groups[key].append(item)
    return {key: index_by_name(group) for key, group in groups.items()}


def check_dependencies(groups, kind: str) -> None:
    for scope, members in groups.items():
        graph = TopologicalSorter()
        for item in members.values():
            for dependency in item.dependencies:
                if dependency not in members:
                    raise ValueError(
                        f"Unknown {kind} dependency {dependency!r} for {scope}/{item.name}."
                    )
            graph.add(item.name, *item.dependencies)
        try:
            tuple(graph.static_order())
        except CycleError as error:
            cycle = " -> ".join(error.args[1])
            raise ValueError(
                f"{kind.capitalize()} dependency cycle in {scope}: {cycle}."
            ) from error


def find(items, name: str, kind: str):
    for item in items:
        if item.name == name:
            return item
    raise ValueError(f"Unknown {kind} {name!r}.")


@dataclass(frozen=True)
class Project:
    tenants: tuple[Tenant, ...] = ()
    environments: tuple[Environment, ...] = ()
    stacks: tuple[Stack, ...] = ()
    services: tuple[Service, ...] = ()

    def __post_init__(self):
        tenants = index_by_name(self.tenants)
        environments = index_by_name(self.environments)
        for environment in self.environments:
            if environment.tenant not in tenants:
                raise ValueError(
                    f"Unknown tenant {environment.tenant!r} for {environment.name!r}."
                )
        check_dependencies(group_by_scope(self.stacks, "tenant", tenants), "stack")
        check_dependencies(
            group_by_scope(self.services, "environment", environments), "service"
        )

    def environment(self, name: str) -> Environment:
        return find(self.environments, name, "environment")

    def stack(self, tenant: str, name: str) -> Stack:
        find(self.tenants, tenant, "tenant")
        return find(
            (item for item in self.stacks if item.tenant == tenant), name, "stack"
        )

    def services_for(
        self, environment: str, selection: tuple[str, ...] = ()
    ) -> tuple[Service, ...]:
        self.environment(environment)
        services = tuple(
            item for item in self.services if item.environment == environment
        )
        if selection:
            return tuple(
                find(services, name, "service") for name in dict.fromkeys(selection)
            )
        if not services:
            raise ValueError(f"No services registered in {environment!r}.")
        return services

    def inventory(self) -> dict:
        return {
            "tenants": [
                {"name": t.name, "description": t.description} for t in self.tenants
            ],
            "environments": [
                {"name": e.name, "tenant": e.tenant, "namespace": e.namespace}
                for e in self.environments
            ],
            "stacks": [
                {
                    "name": s.name,
                    "tenant": s.tenant,
                    "construct": s.construct.__name__,
                    "dependencies": list(s.dependencies),
                }
                for s in self.stacks
            ],
            "services": [
                {
                    "name": s.name,
                    "environment": s.environment,
                    "construct": s.construct.__name__,
                    "dependencies": list(s.dependencies),
                }
                for s in self.services
            ],
        }


def load_project(reference: str | None = None) -> Project:
    reference = reference or os.getenv("ARRANGER_CONFIG")
    if not reference:
        raise ValueError("Set ARRANGER_CONFIG or pass --config to select a project.")
    module_name, separator, attribute = reference.partition(":")
    if separator:
        project = getattr(import_module(module_name), attribute)
    else:
        config_file = Path(reference).expanduser().resolve(strict=True)
        sys.path.insert(0, str(config_file.parent))
        try:
            project = run_path(str(config_file))["PROJECT"]
        finally:
            sys.path.pop(0)
    if not isinstance(project, Project):
        raise ValueError(
            "The configuration must export an arranger_core.context.Project instance."
        )
    return project
