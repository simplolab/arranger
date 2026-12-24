"""Two independent Terraform states, one cluster, two application environments."""

from arranger_conf import BasicK8sConf, BasicTfConf
from arranger_core.configuration import (
    ClusterConfig,
    ProjectConfig,
    ServiceConfig,
    StackOutput,
)


class TfConf:
    class LocalDefaults(BasicTfConf):
        BACKEND = {"local": {"path": "terraform.tfstate"}}
        KIND_NODE_IMAGE = "kindest/node:v1.34.0"

    class Example(LocalDefaults):
        CLUSTER = "arranger-local"
        ALL_STACKS = ["kind-cluster", "kubernetes-app"]
        STACK_INPUTS = {
            "kubernetes-app": {
                "KUBERNETES_CONFIG_PATH": StackOutput(
                    "kind-cluster", "kubeconfig_path"
                ),
                "KUBERNETES_CONFIG_CONTEXT": StackOutput(
                    "kind-cluster", "context_name"
                ),
            },
        }
        STACK_ENVIRONMENTS = {"kubernetes-app": ["preview", "review"]}


class K8sConf:
    class Preview(BasicK8sConf):
        TENANT = "example"
        ALL_SERVICES = ["web"]

    class Review(Preview):
        SERVICE_OVERRIDES = {"web": ServiceConfig(parameters={"replicas": 2})}


PROJECT = ProjectConfig.from_conf(
    TfConf,
    K8sConf,
    clusters=(
        ClusterConfig(
            "arranger-local",
            service_defaults={"web": {"image": "nginx:1.28-alpine"}},
        ),
    ),
)
