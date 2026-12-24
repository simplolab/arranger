"""The shared configuration used by task discovery, generation and inventory."""

from __future__ import annotations

from collections import defaultdict
from contextlib import contextmanager
from contextvars import ContextVar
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
    cluster: str | None = None

    def __post_init__(self):
        check_name(self.name)


@dataclass(frozen=True)
class Cluster:
    name: str

    def __post_init__(self):
        check_name(self.name)


@dataclass(frozen=True)
class Environment:
    name: str
    tenant: str
    namespace: str
    labels: dict[str, str] = field(default_factory=dict)
    service_groups: dict[str, tuple[str, ...]] = field(default_factory=dict)
    auto_deploy_from_main_branch: bool = False
    auto_deploy_excluded_services: tuple[str, ...] = ()

    def __post_init__(self):
        for name in (self.name, self.tenant, self.namespace):
            check_name(name)


@dataclass(frozen=True)
class StackSource:
    """Named parameters supplied by one upstream state."""

    backend: dict[str, dict[str, Any]]
    outputs: dict[str, str]


@dataclass(frozen=True)
class Workload:
    environment: Environment
    services: tuple[Service, ...]


@dataclass(frozen=True)
class Readiness:
    """Wait for a condition or rollout. Services default to their own name and namespace."""

    resource: str
    condition: str
    name: str | None = None
    namespace: str | None = None
    timeout: int = 240

    def __post_init__(self):
        if not re.fullmatch(r"[a-z][a-z0-9.-]*", self.resource) or not re.fullmatch(
            r"[A-Za-z][A-Za-z0-9.-]*", self.condition
        ):
            raise ValueError("Invalid readiness resource or condition.")
        if self.name is not None and not re.fullmatch(
            r"[a-z0-9][a-z0-9.-]*", self.name
        ):
            raise ValueError("Invalid readiness resource name.")
        if self.namespace is not None:
            check_name(self.namespace)
        if not isinstance(self.timeout, int) or self.timeout <= 0:
            raise ValueError("Readiness timeout must be positive.")


@dataclass(frozen=True)
class Stack:
    name: str
    tenant: str
    construct: type
    parameters: dict[str, Any] = field(default_factory=dict)
    dependencies: tuple[str, ...] = ()
    prevent_destroy: bool = False
    backend: dict[str, dict[str, Any]] = field(default_factory=dict)
    sources: dict[str, StackSource] = field(default_factory=dict)
    cluster: str | None = None
    workloads: tuple[Workload, ...] = ()
    tf_conf: type | None = None
    description: str | None = None
    provides: dict[str, tuple[Readiness, ...]] = field(default_factory=dict)

    def __post_init__(self):
        for name in (self.name, self.tenant):
            check_name(name)
        for capability, checks in self.provides.items():
            check_name(capability)
            if any(
                not isinstance(check, Readiness) or not check.name for check in checks
            ):
                raise ValueError("Stack readiness requires a named resource.")
        if self.sources:
            for source in self.sources:
                check_name(source)
            dependencies = tuple(dict.fromkeys((*self.dependencies, *self.sources)))
            object.__setattr__(self, "dependencies", dependencies)


@dataclass(frozen=True)
class Service:
    name: str
    environment: str
    construct: type
    parameters: dict[str, Any] = field(default_factory=dict)
    dependencies: tuple[str, ...] = ()
    dependency_checks: tuple[str, ...] = ()
    readiness: tuple[Readiness, ...] = ()

    def __post_init__(self):
        if any(
            not isinstance(check, Readiness) or check.namespace
            for check in self.readiness
        ):
            raise ValueError("Service readiness must use the environment namespace.")
        for name in (self.name, self.environment, *self.dependency_checks):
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
    clusters: tuple[Cluster, ...] = ()

    def __post_init__(self):
        tenants = index_by_name(self.tenants)
        clusters = index_by_name(self.clusters)
        environments = index_by_name(self.environments)
        for tenant in self.tenants:
            if tenant.cluster is not None and tenant.cluster not in clusters:
                raise ValueError(
                    f"Unknown cluster {tenant.cluster!r} for {tenant.name!r}."
                )
        for environment in self.environments:
            if environment.tenant not in tenants:
                raise ValueError(
                    f"Unknown tenant {environment.tenant!r} for {environment.name!r}."
                )
        check_dependencies(group_by_scope(self.stacks, "tenant", tenants), "stack")
        by_environment = group_by_scope(self.services, "environment", environments)
        check_dependencies(by_environment, "service")
        for service in self.services:
            self.service_infra(service)
        for env in self.environments:
            names = set(by_environment.get(env.name, ()))
            if not isinstance(env.auto_deploy_from_main_branch, bool):
                raise ValueError(
                    f"{env.name}.AUTO_DEPLOY_FROM_MAIN_BRANCH must be boolean."
                )
            unknown = set(env.auto_deploy_excluded_services) - names
            if unknown:
                raise ValueError(
                    f"{env.name}.AUTO_DEPLOY_EXCLUDED_SERVICES contains unknown services: {sorted(unknown)}."
                )
            if "all-services" in names:
                raise ValueError("The service name 'all-services' is reserved.")
            for group, members in env.service_groups.items():
                check_name(group)
                if group == "all-services" or group in names:
                    raise ValueError(f"Reserved or ambiguous service group {group!r}.")
                if (
                    not members
                    or set(members) - names
                    or len(set(members)) != len(members)
                ):
                    raise ValueError(
                        f"Invalid members in service group {group!r} for {env.name!r}."
                    )

    def environment(self, name: str) -> Environment:
        return find(self.environments, name, "environment")

    def stack(self, tenant: str, name: str) -> Stack:
        find(self.tenants, tenant, "tenant")
        return find(
            (item for item in self.stacks if item.tenant == tenant), name, "stack"
        )

    def infra_stack(self, tenant: str, check: str) -> Stack:
        matches = [
            s
            for s in self.stacks
            if s.tenant == tenant and (s.name == check or check in s.provides)
        ]
        if len(matches) != 1:
            raise ValueError(
                f"Expected one stack providing {check!r} in tenant {tenant!r}, found {len(matches)}."
            )
        return matches[0]

    def service_infra(self, service: Service) -> dict[str, str]:
        """Resolve the chart's requirements in its environment's tenant."""
        if not service.dependency_checks:
            return {}
        tenant = self.environment(service.environment).tenant
        return {
            key: self.infra_stack(tenant, key).name for key in service.dependency_checks
        }

    def stack_order(self, tenant: str, name: str) -> tuple[Stack, ...]:
        """Limit execution to the target and its transitive prerequisites."""
        target = self.stack(tenant, name)
        members = {s.name: s for s in self.stacks if s.tenant == tenant}
        graph = TopologicalSorter()
        pending = [target]
        visited = set()
        while pending:
            current = pending.pop()
            if current.name in visited:
                continue
            visited.add(current.name)
            graph.add(current.name, *current.dependencies)
            pending.extend(members[dep] for dep in reversed(current.dependencies))
        return tuple(members[key] for key in graph.static_order())

    def services_for(
        self, environment: str, selection: tuple[str, ...] = ()
    ) -> tuple[Service, ...]:
        env = self.environment(environment)
        services = tuple(
            item for item in self.services if item.environment == environment
        )
        from arranger_globals.service_selection import resolve_environment_services

        names = resolve_environment_services(
            tuple(item.name for item in services), env.service_groups, selection
        )
        if not names:
            raise ValueError(f"No services registered in {environment!r}.")
        return tuple(find(services, name, "service") for name in names)

    def inventory(self) -> dict:
        tenant_rows = []
        cluster_by_tenant = {
            tenant.name: tenant.cluster
            for tenant in self.tenants
            if tenant.cluster is not None
        }
        for tenant in self.tenants:
            row = {"name": tenant.name, "description": tenant.description}
            if tenant.name in cluster_by_tenant:
                row["cluster"] = cluster_by_tenant[tenant.name]
            tenant_rows.append(row)

        environment_rows = []
        for environment in self.environments:
            row = {
                "name": environment.name,
                "tenant": environment.tenant,
                "namespace": environment.namespace,
            }
            if environment.tenant in cluster_by_tenant:
                row["cluster"] = cluster_by_tenant[environment.tenant]
            environment_rows.append(row)

        inventory = {
            "tenants": tenant_rows,
            "environments": environment_rows,
            "stacks": [
                {
                    "name": s.name,
                    "tenant": s.tenant,
                    "construct": s.construct.__name__,
                    "dependencies": list(s.dependencies),
                    **(
                        {"environments": [w.environment.name for w in s.workloads]}
                        if s.workloads
                        else {}
                    ),
                }
                for s in self.stacks
            ],
            "services": [
                {
                    "name": s.name,
                    "environment": s.environment,
                    "construct": s.construct.__name__,
                    "dependencies": list(s.dependencies),
                    **(
                        {"requires_infra": self.service_infra(s)}
                        if s.dependency_checks
                        else {}
                    ),
                }
                for s in self.services
            ],
        }
        if self.clusters:
            inventory["clusters"] = [
                {"name": cluster.name} for cluster in self.clusters
            ]
        return inventory


_active_project: ContextVar[Project | None] = ContextVar(
    "arranger_project", default=None
)


@contextmanager
def project_scope(project: Project):
    """Keep built-in and nested tasks on the same resolved project for this run."""
    token = _active_project.set(project)
    try:
        yield
    finally:
        _active_project.reset(token)


def load_project(reference: str | None = None) -> Project:
    from .configuration import ProjectConfig

    active = _active_project.get()
    if active is not None:
        if reference is not None:
            raise ValueError("Cannot override a bound project with --config.")
        return active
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
            namespace = run_path(str(config_file))
            project = namespace.get("PROJECT", namespace.get("TfConf"))
        finally:
            sys.path.pop(0)
    if isinstance(project, type):
        project = ProjectConfig.from_tf_conf(project)
    if isinstance(project, ProjectConfig):
        return project.resolve()
    if isinstance(project, Project):
        return project
    raise ValueError("The configuration must export TfConf or a PROJECT instance.")
