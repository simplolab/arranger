"""Small multi-tenant Terraform project using only local data resources."""

from arranger_conf import BasicTfConf


class Defaults(BasicTfConf):
    BACKEND = {"local": {"path": "terraform.tfstate"}}
    ALL_STACKS = ["state-record", "network-plan"]
    STATE_RECORDS = [{"name": "inventory", "value": "initial"}]
    NETWORK_CIDR = "192.0.2.0/24"
    NETWORK_SUBNETS = [
        {"name": "public", "cidr": "192.0.2.0/26"},
        {"name": "private", "cidr": "192.0.2.64/26"},
    ]


class TfConf:
    class Alpha(Defaults):
        DESCRIPTION = "First local tenant"

    class Beta(Defaults):
        DESCRIPTION = "Second local tenant"
