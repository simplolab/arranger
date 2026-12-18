"""One registered stack and service, configured in a separate project."""

from arranger_core.configuration import (
    ClusterConfig,
    EnvironmentConfig,
    ProjectConfig,
    ServiceConfig,
    StackConfig,
    TenantConfig,
)

PROJECT = ProjectConfig(
    tenants=(
        TenantConfig(
            "example",
            cluster="shared",
            stacks=("state-record",),
            stack_settings={
                "state-record": StackConfig(
                    parameters={"records": [{"name": "inventory", "value": "initial"}]},
                    backend={"local": {"path": "terraform.tfstate"}},
                ),
            },
        ),
    ),
    clusters=(
        ClusterConfig(
            "shared",
            service_defaults={"web": {"image": "nginx:1.28-alpine", "port": 80}},
            labels={"app.kubernetes.io/part-of": "context-example"},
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
