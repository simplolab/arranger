"""Terraform tenant settings."""

import os

from arranger_conf import BasicTfConf
from arranger_core.configuration import StackOutput


class TfConf:
    class Demo(BasicTfConf):
        CLUSTER = os.getenv("ARRANGER_CNPG_CLUSTER", "arranger-cnpg")
        ALL_STACKS = ["kind-cluster", "k8s-operator-stack"]
        STACK_INPUTS = {
            "k8s-operator-stack": {
                "HELM_CONFIG_PATH": StackOutput("kind-cluster", "kubeconfig_path"),
                "HELM_CONFIG_CONTEXT": StackOutput("kind-cluster", "context_name"),
            }
        }
        K8S_OPERATOR_STACK_CONFIG = {
            "cnpg": {
                "namespace": "cnpg-system",
                "helm_chart_version": "0.30.0",
                "replica_count": 1,
            }
        }
        BACKEND = {"local": {"path": "terraform.tfstate"}}
        KIND_NODE_IMAGE = "kindest/node:v1.36.1"
        if os.getenv("ARRANGER_CNPG_USERNS") == "1":
            KIND_FEATURE_GATES = {"KubeletInUserNamespace": True}
