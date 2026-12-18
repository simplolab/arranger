"""Framework-owned catalogs corresponding to VALID_STACKS and valid_services."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any


@dataclass(frozen=True)
class ConstructDefinition:
    construct: type
    defaults: Mapping[str, Any] = field(default_factory=dict)
    implementations: Mapping[str, type] = field(default_factory=dict)

    def implementation(self, scope: str) -> type:
        if scope in self.implementations:
            return self.implementations[scope]
        return self.construct


@dataclass(frozen=True)
class Registries:
    stacks: Mapping[str, ConstructDefinition]
    services: Mapping[str, ConstructDefinition]


def builtin_registries() -> Registries:
    from arranger_cdk8s.services import ScheduledJob, WebService, WorkerService
    from arranger_cdktn.kubernetes import KindClusterStack, KubernetesAppStack
    from arranger_cdktn.stacks import DataStack, ModuleStack, NetworkPlanStack

    return Registries(
        stacks=MappingProxyType(
            {
                "kind-cluster": ConstructDefinition(KindClusterStack),
                "kubernetes-app": ConstructDefinition(KubernetesAppStack),
                "state-record": ConstructDefinition(DataStack),
                "network-plan": ConstructDefinition(NetworkPlanStack),
                "local-module": ConstructDefinition(ModuleStack),
            }
        ),
        services=MappingProxyType(
            {
                "web": ConstructDefinition(WebService, {"port": 80, "replicas": 1}),
                "worker": ConstructDefinition(WorkerService, {"replicas": 1}),
                "scheduled": ConstructDefinition(ScheduledJob),
            }
        ),
    )
