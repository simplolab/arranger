"""Two independent Terraform states, one cluster, two application environments."""

from arranger_core.configuration import (
    ClusterConfig,
    EnvironmentConfig,
    ProjectConfig,
    ServiceConfig,
    StackConfig,
    StackOutput,
    TenantConfig,
)

PROJECT = ProjectConfig(
    tenants=(
        TenantConfig(
            "example",
            cluster="arranger-local",
            backend={"local": {"path": "terraform.tfstate"}},
            stacks=("kind-cluster", "kubernetes-app"),
            stack_settings={
                "kind-cluster": StackConfig(
                    parameters={"node_image": "kindest/node:v1.34.0"},
                ),
                "kubernetes-app": StackConfig(
                    inputs={
                        "config_path": StackOutput("kind-cluster", "kubeconfig_path"),
                        "config_context": StackOutput("kind-cluster", "context_name"),
                    },
                    environments=("preview", "review"),
                ),
            },
        ),
    ),
    clusters=(
        ClusterConfig(
            "arranger-local",
            service_defaults={"web": {"image": "nginx:1.28-alpine"}},
        ),
    ),
    environments=(
        EnvironmentConfig("preview", "example", "preview", services=("web",)),
        EnvironmentConfig(
            "review",
            "example",
            "review",
            services=("web",),
            service_overrides={"web": ServiceConfig(parameters={"replicas": 2})},
        ),
    ),
)
