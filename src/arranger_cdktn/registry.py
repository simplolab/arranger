"""Terraform stack catalog. Tenants select entries by their stable IDs."""

from types import MappingProxyType
from arranger_core.registry import ConstructDefinition

_PACKAGE = "arranger_cdktn.arranger_terraform_stacks"

VALID_STACKS = MappingProxyType(
    {
        "kind-cluster": ConstructDefinition(
            f"{_PACKAGE}.kind_cluster_stack:KindClusterStack"
        ),
        "kubernetes-app": ConstructDefinition(
            f"{_PACKAGE}.kubernetes_app_stack:KubernetesAppStack"
        ),
        "state-record": ConstructDefinition(f"{_PACKAGE}.state_record_stack:DataStack"),
        "network-plan": ConstructDefinition(
            f"{_PACKAGE}.network_plan_stack:NetworkPlanStack"
        ),
        "local-module": ConstructDefinition(
            f"{_PACKAGE}.local_module_stack:ModuleStack"
        ),
    }
)
