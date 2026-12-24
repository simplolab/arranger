"""Kubernetes service catalog. Environments select entries by their stable IDs."""

from collections.abc import Mapping
from types import MappingProxyType
from arranger_core.registry import ConstructDefinition

_PACKAGE = "arranger_cdk8s.arranger_services"


def valid_services() -> Mapping[str, ConstructDefinition]:
    return MappingProxyType(
        {
            "web": ConstructDefinition(
                f"{_PACKAGE}.web:WebService", {"port": 80, "replicas": 1}
            ),
            "worker": ConstructDefinition(
                f"{_PACKAGE}.worker:WorkerService", {"replicas": 1}
            ),
            "postgres": ConstructDefinition(f"{_PACKAGE}.postgres:CloudNativePostgres"),
            "scheduled": ConstructDefinition(f"{_PACKAGE}.scheduled:ScheduledJob"),
        }
    )
