from constructs import Construct

from arranger_core.network import Network, VNetRegistry
from arranger_core.context import Stack

from .basic_stack import BasicStack


class NetworkPlanStack(BasicStack):
    """Describe validated networks using the built-in Terraform data resource."""

    def __init__(self, scope: Construct, config: Stack):
        super().__init__(scope, config)
        network = Network(config.name, config.parameters["cidr"])
        registry = VNetRegistry(network)
        parent = self.data_record("network", network.cidr)
        for row in config.parameters["subnets"]:
            subnet = Network(row["name"], row["cidr"])
            registry.register(subnet)
            self.data_record(subnet.name, subnet.cidr, parent)
