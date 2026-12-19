"""Terraform tenant configuration. This file can also run on its own."""

from pathlib import Path

from arranger_conf import BasicTfConf


class TfConf:
    class Example(BasicTfConf):
        DESCRIPTION = "Local infrastructure examples"
        CLUSTER = "local"
        ALL_STACKS = ["state-record", "network-plan", "local-module"]
        STACK_DEPENDENCIES = {"network-plan": ["state-record"]}

        STATE_RECORDS = [{"name": "inventory", "value": "initial"}]
        NETWORK_CIDR = "192.0.2.0/24"
        NETWORK_SUBNETS = [
            {"name": "public", "cidr": "192.0.2.0/26"},
            {"name": "private", "cidr": "192.0.2.64/26"},
        ]
        MODULE_SOURCE = str(
            Path(__file__).resolve().parent / "terraform" / "record_module"
        )
        MODULE_VARIABLES = {"name": "example"}
