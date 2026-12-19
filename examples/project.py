"""An example of the configuration kept in a project's own repository."""

from arranger_cdktf_conf import TfConf
from arranger_core.configuration import (
    ClusterConfig,
    EnvironmentConfig,
    ProjectConfig,
)
from kubernetes.scheduled import SERVICE as scheduled
from kubernetes.web import SERVICE as web
from kubernetes.worker import SERVICE as worker

services = {"web": web, "worker": worker, "scheduled": scheduled}

PROJECT = ProjectConfig.from_tf_conf(
    TfConf,
    clusters=(ClusterConfig("local"),),
    environments=(
        EnvironmentConfig(
            "sandbox",
            "example",
            "sandbox",
            services=tuple(services),
            service_overrides=services,
            service_groups={"all-ui": ("web",), "all-core": ("worker", "scheduled")},
        ),
    ),
)
