"""Resolve the external configuration through Arranger's tenant and environment registries."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field, replace
import re
from typing import Any

from arranger_conf import BasicK8sConf, BasicServiceConf, BasicTfConf
from arranger_globals import ByEnvironment, ByTenant

from .context import (
    Cluster,
    Environment,
    Project,
    Service,
    Stack,
    Tenant,
    check_name,
    index_by_name,
)
from .registry import Registries, builtin_registries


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
    auto_deploy_from_main_branch: bool = False
    auto_deploy_excluded_services: tuple[str, ...] = ()

    @classmethod
    def from_k8s_conf(
        cls,
        config: type[BasicK8sConf],
        *,
        tenant: str | None = None,
        registries: Registries | None = None,
    ) -> EnvironmentConfig:
        name = config.ENVIRONMENT
        tenant = tenant or getattr(config, "TENANT", None)
        if not tenant:
            raise ValueError(
                f"Set TENANT or register the owner of environment {name!r}."
            )
        if not isinstance(config.ALL_SERVICES, (list, tuple, dict)):
            raise ValueError(f"{name}.ALL_SERVICES must contain service IDs.")
        groups = {}
        for alias, members in (
            ("all-ui", config.UI_SERVICES),
            ("all-core", config.CORE_SERVICES),
        ):
            if members:
                groups[alias] = tuple(members)
        overrides = deepcopy(config.SERVICE_OVERRIDES)
        services = (registries or builtin_registries()).services
        for service_name in config.ALL_SERVICES:
            if service_name not in services:
                continue
            definition = services[service_name]
            class_name = (
                definition.construct.rpartition(":")[2]
                if isinstance(definition.construct, str)
                else definition.construct.__name__
            )
            service_config = getattr(config, class_name, None)
            if service_config is None:
                continue
            if not isinstance(service_config, type) or not issubclass(
                service_config, BasicServiceConf
            ):
                raise ValueError(f"{name}.{class_name} must extend BasicServiceConf.")
            parameters = {
                attr.lower(): deepcopy(getattr(service_config, attr))
                for attr in dir(service_config)
                if attr.isupper() and not attr.startswith("_")
            }
            if service_name in overrides:
                raise ValueError(
                    f"Duplicate settings for {service_name!r} in {name!r}."
                )
            overrides[service_name] = ServiceConfig(parameters=parameters)
        return cls(
            name,
            tenant,
            config.NAMESPACE or name,
            tuple(config.ALL_SERVICES),
            overrides,
            deepcopy(config.LABELS),
            groups,
            config.AUTO_DEPLOY_FROM_MAIN_BRANCH,
            tuple(config.AUTO_DEPLOY_EXCLUDED_SERVICES),
        )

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

    @classmethod
    def from_conf(
        cls,
        tf_conf: type,
        k8s_conf: type,
        *,
        clusters: tuple[ClusterConfig, ...] | None = None,
        arranger_conf: type | None = None,
        registries: Registries | None = None,
    ) -> ProjectConfig:
        """Join tenant, infrastructure and environment configuration registries."""
        owners = {}
        if arranger_conf is not None:
            for tenant_name, info in arranger_conf.TENANTS.items():
                check_name(tenant_name)
                for environment in info.get("environments", ()):
                    check_name(environment)
                    if environment in owners:
                        raise ValueError(
                            f"Environment {environment!r} belongs to more than one tenant."
                        )
                    owners[environment] = tenant_name
        environments = []
        for config in vars(k8s_conf).values():
            if not (
                isinstance(config, type)
                and issubclass(config, BasicK8sConf)
                and config.ALL_SERVICES is not None
            ):
                continue
            owner = owners.get(config.ENVIRONMENT)
            declared = getattr(config, "TENANT", None)
            if owner and declared and owner != declared:
                raise ValueError(
                    f"Conflicting tenant for environment {config.ENVIRONMENT!r}."
                )
            environments.append(
                EnvironmentConfig.from_k8s_conf(
                    config, tenant=owner, registries=registries
                )
            )
        project = cls.from_tf_conf(
            tf_conf, clusters=clusters, environments=tuple(environments)
        )
        if arranger_conf is not None:
            known_tenants = {tenant.name for tenant in project.tenants}
            extra_tenants = set(arranger_conf.TENANTS) - known_tenants
            if extra_tenants:
                raise ValueError(
                    f"Unknown tenants in ArrangerConf: {', '.join(sorted(extra_tenants))}."
                )
            configured = {env.name for env in project.environments}
            missing = set(owners) - configured
            if missing:
                raise ValueError(
                    f"Unknown environments in ArrangerConf: {', '.join(sorted(missing))}."
                )
            tenants = []
            for tenant in project.tenants:
                record = arranger_conf.TENANTS.get(tenant.name, {})
                cluster_name = record.get("cluster_name")
                if cluster_name and tenant.cluster and cluster_name != tenant.cluster:
                    raise ValueError(f"Conflicting cluster for tenant {tenant.name!r}.")
                tenants.append(
                    replace(
                        tenant,
                        description=record.get("description", tenant.description),
                        cluster=cluster_name or tenant.cluster,
                    )
                )
            project = replace(project, tenants=tuple(tenants))
            existing = {cluster.name for cluster in project.clusters}
            additional = tuple(
                ClusterConfig(name)
                for name in dict.fromkeys(
                    tenant.cluster
                    for tenant in tenants
                    if tenant.cluster and tenant.cluster not in existing
                )
            )
            project = replace(project, clusters=(*project.clusters, *additional))
        return project

    def resolve(self, registries: Registries | None = None) -> Project:
        catalog = registries if registries is not None else builtin_registries()
        for definitions in (self.tenants, self.clusters, self.environments):
            index_by_name(definitions)
        for cluster in self.clusters:
            for name in cluster.service_defaults:
                if name not in catalog.services:
                    raise ValueError(f"Unknown registered service {name!r}.")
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
                service for context in environments for service in context.services()
            ),
            clusters=tuple(Cluster(cluster.name) for cluster in self.clusters),
        )
