from arranger_core.configuration import StackConfig

STACK = StackConfig(
    dependencies=("state-record",),
    parameters={
        "cidr": "192.0.2.0/24",
        "subnets": [
            {"name": "public", "cidr": "192.0.2.0/26"},
            {"name": "private", "cidr": "192.0.2.64/26"},
        ],
    },
)
