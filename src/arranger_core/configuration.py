"""Resolve the external configuration through Arranger's tenant and environment registries."""

from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy
from dataclasses import dataclass, field
import re
from typing import Any

from arranger_cdktn.registry import stack_definition
from arranger_conf import BasicTfConf

from .context import (
    Cluster,
    Environment,
    Project,
    Service,
    Stack,
    StackSource,
    Tenant,
    Workload,
    check_name,
    find,
    index_by_name,
)
from .registry import ConstructDefinition, Registries, builtin_registries


@dataclass(frozen=True)
class StackOutput:
    """A root output of another stack in the same tenant."""

    stack: str
    name: str

    def __post_init__(self):
        check_name(self.stack)
        if not re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_-]*", self.name):
            raise ValueError(f"Invalid Terraform output name {self.name!r}.")


@dataclass(frozen=True)
class StackConfig:
    parameters: dict[str, Any] = field(default_factory=dict)
    backend: dict[str, dict[str, Any]] | None = None
    dependencies: tuple[str, ...] = ()
    prevent_destroy: bool = False
    inputs: dict[str, StackOutput] = field(default_factory=dict)
    environments: tuple[str, ...] = ()


@dataclass(frozen=True)
class ServiceConfig:
    parameters: dict[str, Any] = field(default_factory=dict)
    dependencies: tuple[str, ...] = ()


@dataclass(frozen=True)
class ClusterConfig:
    name: str
    service_defaults: dict[str, dict[str, Any]] = field(default_factory=dict)
    labels: dict[str, str] = field(default_factory=dict)

    def __post_init__(self):
        check_name(self.name)


@dataclass(frozen=True)
class TenantConfig:
    name: str
    description: str = ""
    cluster: str | None = None
    stacks: tuple[str, ...] = ()
    stack_settings: dict[str, StackConfig] = field(default_factory=dict)
    backend: dict[str, dict[str, Any]] = field(default_factory=dict)
    tf_conf: type[BasicTfConf] | None = None

    @classmethod
    def from_tf_conf(cls, config: type[BasicTfConf]) -> TenantConfig:
        if not isinstance(config.ALL_STACKS, (list, tuple)):
            raise ValueError(
                f"{config.TENANT}.ALL_STACKS must be a list or tuple of stack IDs."
            )
        settings = {}
        for name in (
            set(config.STACK_DEPENDENCIES)
            | set(config.STACK_INPUTS)
            | set(config.STACK_ENVIRONMENTS)
        ):
            for attribute, source in config.STACK_INPUTS.get(name, {}).items():
                if (
                    not isinstance(attribute, str)
                    or not attribute.isidentifier()
                    or not attribute.isupper()
                    or hasattr(config, attribute)
                ):
                    raise ValueError(
                        f"Invalid or conflicting input {attribute!r} for {name!r}."
                    )
                if not isinstance(source, StackOutput):
                    raise ValueError(f"Expected a StackOutput for {attribute!r}.")
            settings[name] = StackConfig(
                dependencies=tuple(config.STACK_DEPENDENCIES.get(name, ())),
                inputs=dict(config.STACK_INPUTS.get(name, {})),
                environments=tuple(config.STACK_ENVIRONMENTS.get(name, ())),
            )
        return cls(
            name=config.TENANT,
            description=config.DESCRIPTION,
            cluster=config.CLUSTER,
            stacks=tuple(config.ALL_STACKS),
            stack_settings=settings,
            backend=deepcopy(config.BACKEND),
            tf_conf=config,
        )

    def __post_init__(self):
        check_name(self.name)


@dataclass(frozen=True)
class EnvironmentConfig:
    name: str
    tenant: str
    namespace: str
    services: tuple[str, ...] = ()
    service_overrides: dict[str, ServiceConfig] = field(default_factory=dict)
    labels: dict[str, str] = field(default_factory=dict)
    service_groups: dict[str, tuple[str, ...]] = field(default_factory=dict)

    def __post_init__(self):
        for name in (self.name, self.tenant, self.namespace):
            check_name(name)


@dataclass(frozen=True)
class ProjectConfig:
    tenants: tuple[TenantConfig, ...] = ()
    clusters: tuple[ClusterConfig, ...] = ()
    environments: tuple[EnvironmentConfig, ...] = ()

    @classmethod
    def from_tf_conf(
        cls,
        tf_conf: type,
        *,
        clusters: tuple[ClusterConfig, ...] | None = None,
        environments: tuple[EnvironmentConfig, ...] = (),
    ) -> ProjectConfig:
        """Discover concrete tenants. Shared base classes leave ALL_STACKS unset."""
        tenants = tuple(
            TenantConfig.from_tf_conf(config)
            for config in vars(tf_conf).values()
            if isinstance(config, type)
            and issubclass(config, BasicTfConf)
            and config.ALL_STACKS is not None
        )
        if not tenants:
            raise ValueError("TfConf must declare a tenant with ALL_STACKS.")
        if clusters is None:
            names = dict.fromkeys(t.cluster for t in tenants if t.cluster is not None)
            clusters = tuple(ClusterConfig(name) for name in names)
        return cls(tenants=tenants, clusters=clusters, environments=environments)

    def resolve(self, registries: Registries | None = None) -> Project:
        catalog = registries if registries is not None else builtin_registries()
        for definitions in (self.tenants, self.clusters, self.environments):
            index_by_name(definitions)
        for cluster in self.clusters:
            for name in cluster.service_defaults:
                _registered(catalog.services, name, "service")
        tenants = [ByTenant(self, tenant.name, catalog) for tenant in self.tenants]
        environments = [
            ByEnvironment(self, environment.name, catalog)
            for environment in self.environments
        ]
        return Project(
            tenants=tuple(context.tenant for context in tenants),
            environments=tuple(context.environment for context in environments),
            stacks=tuple(
                context.stack(name)
                for context in tenants
                for name in context.config.stacks
            ),
            services=tuple(
                context.service(name)
                for context in environments
                for name in context.config.services
            ),
            clusters=tuple(Cluster(cluster.name) for cluster in self.clusters),
        )


def _registered(
    definitions: Mapping[str, ConstructDefinition], name: str, kind: str
) -> ConstructDefinition:
    if name not in definitions:
        raise ValueError(f"Unknown registered {kind} {name!r}.")
    return definitions[name]


def _check_allowlist(
    names: tuple[str, ...], overrides: Mapping[str, Any], kind: str, scope: str
) -> None:
    if len(set(names)) != len(names):
        raise ValueError(f"Duplicate {kind} in the allowlist for {scope!r}.")
    extra = overrides.keys() - set(names)
    if extra:
        raise ValueError(
            f"{kind.capitalize()} overrides outside the allowlist for {scope!r}: {', '.join(sorted(extra))}."
        )


def _overlay(base: Mapping[str, Any], overrides: Mapping[str, Any]) -> dict[str, Any]:
    values = deepcopy(dict(base))
    for key, value in overrides.items():
        if (
            isinstance(value, Mapping)
            and key in values
            and isinstance(values[key], Mapping)
        ):
            values[key] = _overlay(values[key], value)
        else:
            values[key] = deepcopy(value)
    return values


class ByTenant:
    """Resolve the selected tenant, its physical cluster, and its allowed stacks."""

    def __init__(
        self, project: ProjectConfig, name: str, registries: Registries | None = None
    ):
        self.project = project
        self.config = find(project.tenants, name, "tenant")
        self.registries = registries if registries is not None else builtin_registries()
        self.cluster = (
            find(project.clusters, self.config.cluster, "cluster")
            if self.config.cluster is not None
            else None
        )
        _check_allowlist(self.config.stacks, self.config.stack_settings, "stack", name)

    @property
    def tenant(self) -> Tenant:
        return Tenant(self.config.name, self.config.description, self.config.cluster)

    def _backend(self, name: str) -> dict:
        settings = self.config.stack_settings.get(name)
        if settings is not None and settings.backend is not None:
            return deepcopy(settings.backend)
        return deepcopy(self.config.backend)

    def _sources(self, settings: StackConfig) -> dict[str, StackSource]:
        outputs: dict[str, dict[str, str]] = {}
        for parameter, ref in settings.inputs.items():
            if parameter in settings.parameters:
                raise ValueError(
                    f"Conflicting value and stack output for {parameter!r}."
                )
            if ref.stack not in self.config.stacks:
                raise ValueError(
                    f"Unknown stack dependency {ref.stack!r} for {self.config.name}."
                )
            outputs.setdefault(ref.stack, {})[parameter] = ref.name
        return {
            name: StackSource(self._backend(name), bindings)
            for name, bindings in outputs.items()
        }

    def _workloads(self, names: tuple[str, ...]) -> tuple[Workload, ...]:
        workloads = []
        namespaces = set()
        for name in names:
            context = ByEnvironment(self.project, name, self.registries)
            if context.config.tenant != self.config.name:
                raise ValueError(f"Environment {name!r} belongs to another tenant.")
            if context.config.namespace in namespaces:
                raise ValueError(
                    f"Duplicate namespace {context.config.namespace!r} in stack."
                )
            namespaces.add(context.config.namespace)
            services = tuple(context.service(key) for key in context.config.services)
            workloads.append(Workload(context.environment, services))
        return tuple(workloads)

    def stack(self, name: str) -> Stack:
        if name not in self.config.stacks:
            raise ValueError(
                f"Stack {name!r} is outside the allowlist for tenant {self.config.name!r}."
            )
        tf_conf = self.config.tf_conf
        if tf_conf is None:
            definition = _registered(self.registries.stacks, name, "stack")
        else:
            check_name(name)
            if name not in tf_conf.VALID_STACKS:
                raise ValueError(
                    f"{tf_conf.TENANT}: {name!r} is missing from VALID_STACKS."
                )
            definition = stack_definition(name, tf_conf.VALID_STACKS[name])
        settings = self.config.stack_settings.get(name, StackConfig())
        return Stack(
            name=name,
            tenant=self.config.name,
            construct=definition.implementation(self.config.name),
            parameters=_overlay(definition.defaults, settings.parameters),
            dependencies=definition.dependencies(settings.dependencies),
            prevent_destroy=(
                tf_conf.PREVENT_DESTROY if tf_conf else settings.prevent_destroy
            ),
            tf_conf=tf_conf,
            description=tf_conf.VALID_STACKS[name]["description"] if tf_conf else None,
            backend=self._backend(name),
            sources=self._sources(settings),
            cluster=self.config.cluster,
            workloads=self._workloads(settings.environments),
        )


class ByEnvironment:
    """Resolve the selected environment through its tenant and shared cluster."""

    def __init__(
        self, project: ProjectConfig, name: str, registries: Registries | None = None
    ):
        self.config = find(project.environments, name, "environment")
        self.tenant = ByTenant(project, self.config.tenant, registries)
        if self.tenant.cluster is None:
            raise ValueError(
                f"Environment {name!r} requires a physical cluster for tenant {self.config.tenant!r}."
            )
        self.cluster = self.tenant.cluster
        _check_allowlist(
            self.config.services, self.config.service_overrides, "service", name
        )

    @property
    def environment(self) -> Environment:
        return Environment(
            self.config.name,
            self.config.tenant,
            self.config.namespace,
            self.cluster.labels | self.config.labels,
            deepcopy(self.config.service_groups),
        )

    def service(self, name: str) -> Service:
        if name not in self.config.services:
            raise ValueError(
                f"Service {name!r} is outside the allowlist for environment {self.config.name!r}."
            )
        definition = _registered(self.tenant.registries.services, name, "service")
        defaults = (
            self.cluster.service_defaults[name]
            if name in self.cluster.service_defaults
            else {}
        )
        settings = (
            self.config.service_overrides[name]
            if name in self.config.service_overrides
            else ServiceConfig()
        )
        return Service(
            name=name,
            environment=self.config.name,
            construct=definition.implementation(self.config.name),
            parameters=_overlay(
                _overlay(definition.defaults, defaults), settings.parameters
            ),
            dependencies=definition.dependencies(settings.dependencies),
        )
