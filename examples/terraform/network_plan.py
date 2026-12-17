from arranger_cdktn.stacks import NetworkPlanStack
from arranger_core.context import Stack

STACK = Stack(
    name="network-plan",
    tenant="example",
    construct=NetworkPlanStack,
    dependencies=("state-record",),
    parameters={
        "cidr": "192.0.2.0/24",
        "subnets": [
            {"name": "public", "cidr": "192.0.2.0/26"},
            {"name": "private", "cidr": "192.0.2.64/26"},
        ],
    },
)
