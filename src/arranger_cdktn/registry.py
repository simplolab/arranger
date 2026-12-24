"""Entries inherited as BasicTfConf.VALID_STACKS, keyed by stable stack ID."""

from arranger_core.registry import ConstructDefinition

VALID_STACKS = {
    "kind-cluster": {
        "class_name": "KindClusterStack",
        "description": "Create a local Kubernetes cluster and export connection settings.",
        "depends_on": [],
    },
    "k8s-operator-stack": {
        "class_name": "K8sOperatorStack",
        "description": "Deploy the Kubernetes operators selected by the tenant.",
        "depends_on": [],
    },
    "helm-release": {
        "class_name": "HelmReleaseStack",
        "description": "Install and manage a platform Helm release on the tenant cluster.",
        "depends_on": [],
    },
    "kubernetes-app": {
        "class_name": "KubernetesAppStack",
        "description": "Manage namespaces and the services selected by each environment.",
        "depends_on": [],
    },
    "state-record": {
        "class_name": "DataStack",
        "description": "Record named values using the built-in Terraform data resource.",
        "depends_on": [],
    },
    "network-plan": {
        "class_name": "NetworkPlanStack",
        "description": "Validate a network and its subnets.",
        "depends_on": [],
    },
    "local-module": {
        "class_name": "ModuleStack",
        "description": "Run a local Terraform module.",
        "depends_on": [],
    },
}


def stack_definition(name: str, entry: dict) -> ConstructDefinition:
    filename = name.replace("-", "_")
    if not filename.endswith("_stack"):
        filename += "_stack"
    module = entry.get("module", f"arranger_cdktn.arranger_terraform_stacks.{filename}")
    return ConstructDefinition(
        f"{module}:{entry['class_name']}", depends_on=tuple(entry["depends_on"])
    )
