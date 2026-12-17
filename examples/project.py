"""An example of the configuration kept in a project's own repository."""

from arranger_core.context import Environment, Project, Tenant
from kubernetes.scheduled import SERVICE as scheduled
from kubernetes.web import SERVICE as web
from kubernetes.worker import SERVICE as worker
from terraform.network_plan import STACK as network_plan
from terraform.local_module import STACK as local_module
from terraform.state_record import STACK as state_record

PROJECT = Project(
    tenants=(Tenant("example", "Local infrastructure examples"),),
    environments=(Environment("sandbox", "example", "sandbox"),),
    stacks=(state_record, network_plan, local_module),
    services=(web, worker, scheduled),
)
