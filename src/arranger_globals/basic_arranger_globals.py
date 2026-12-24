"""Project-backed tenant and environment globals."""

from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy
import re
from typing import Any, Dict, List, TYPE_CHECKING

from arranger_cdktn.registry import stack_definition
from arranger_core.context import (
    Environment,
    Service,
    Stack,
    StackSource,
    Tenant,
    Workload,
    check_name,
    find,
)
from arranger_core.registry import ConstructDefinition, Registries, builtin_registries

if TYPE_CHECKING:
    from arranger_core.configuration import ProjectConfig, StackConfig


def to_kebab(s: str) -> str:
    s = s.replace("_", "-").replace(" ", "-")
    s = re.sub(r"(?<!^)(?=[A-Z])", "-", s)

    return s.lower()


class ArrangerMixin:
    """Properties shared by tenant and environment contexts."""

    @property
    def physical_cluster_name(self) -> str | None:
        """Physical cluster hosting this logical tenant or environment."""
        return self.cluster.name if self.cluster is not None else None

    def items_cfg(
        self,
        items: List[Dict[str, Any]],
        template: str,
    ) -> str:
        """Format a list of dict items into a text block using a template."""

        if items is None:
            raise ValueError("items_cfg: 'items' must be a list, got None.")

        if not isinstance(items, list):
            raise ValueError(
                f"items_cfg: 'items' must be a list of dicts, got {type(items).__name__}."
            )

        if not items:
            raise ValueError("items_cfg: 'items' must not be empty.")

        lines = []
        for item in items:
            if not isinstance(item, dict):
                raise ValueError(
                    "items_cfg: each item must be a dict, "
                    f"got {type(item).__name__}."
                )

            formatted = template.format_map(item).strip("\n")
            lines.append(formatted)

        return "\n".join(lines).rstrip()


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


class ByTenant(ArrangerMixin):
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

    @property
    def k8s_operator_stack_config(self) -> dict:
        if self.config.tf_conf is None:
            return {}
        return deepcopy(self.config.tf_conf.K8S_OPERATOR_STACK_CONFIG)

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
            workloads.append(Workload(context.environment, context.services()))
        return tuple(workloads)

    def stack(self, name: str) -> Stack:
        from arranger_core.configuration import StackConfig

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
        construct = definition.implementation(self.config.name)
        providers = getattr(construct, "provided_infra", None)
        return Stack(
            name=name,
            tenant=self.config.name,
            construct=construct,
            provides=providers(tf_conf) if providers and tf_conf else {},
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


class ByEnvironment(ArrangerMixin):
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
            self.config.auto_deploy_from_main_branch,
            self.config.auto_deploy_excluded_services,
        )

    def services(self) -> tuple[Service, ...]:
        """Resolve the services in the environment's allowlist."""
        return tuple(self.service(name) for name in self.config.services)

    def service(self, name: str) -> Service:
        from arranger_core.configuration import ServiceConfig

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
        construct = definition.implementation(self.config.name)
        parameters = _overlay(
            _overlay(definition.defaults, defaults), settings.parameters
        )
        checks = parameters.pop("dependency_checks", None)
        if checks is None:
            checks = getattr(construct, "dependency_checks", ())
        declared = getattr(construct, "DEPENDS_ON", ())
        if not all(isinstance(value, (tuple, list)) for value in (checks, declared)):
            raise ValueError(f"{name} dependency declarations must be lists or tuples.")
        return Service(
            name=name,
            environment=self.config.name,
            construct=construct,
            parameters=parameters,
            dependencies=definition.dependencies((*declared, *settings.dependencies)),
            dependency_checks=tuple(dict.fromkeys(checks)),
            readiness=tuple(getattr(construct, "readiness", ())),
        )
