"""One registered stack and service, configured in a separate project."""

from arranger_conf import BasicTfConf
from arranger_core.configuration import (
    ClusterConfig,
    EnvironmentConfig,
    ProjectConfig,
    ServiceConfig,
)


class TfConf:
    class Example(BasicTfConf):
        CLUSTER = "shared"
        ALL_STACKS = ["state-record"]
        BACKEND = {"local": {"path": "terraform.tfstate"}}
        STATE_RECORDS = [{"name": "inventory", "value": "initial"}]


PROJECT = ProjectConfig.from_tf_conf(
    TfConf,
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
