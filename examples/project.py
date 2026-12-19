"""An example of the configuration kept in a project's own repository."""

from arranger_core.configuration import (
    ClusterConfig,
    EnvironmentConfig,
    ProjectConfig,
    TenantConfig,
)
from kubernetes.scheduled import SERVICE as scheduled
from kubernetes.web import SERVICE as web
from kubernetes.worker import SERVICE as worker
from terraform.local_module import STACK as local_module
from terraform.network_plan import STACK as network_plan
from terraform.state_record import STACK as state_record

stacks = {
    "state-record": state_record,
    "network-plan": network_plan,
    "local-module": local_module,
}
services = {"web": web, "worker": worker, "scheduled": scheduled}

PROJECT = ProjectConfig(
    tenants=(
        TenantConfig(
            "example",
            "Local infrastructure examples",
            cluster="local",
            stacks=tuple(stacks),
            stack_settings=stacks,
        ),
    ),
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
