from constructs import Construct

from arranger_conf import BasicTfConf
from arranger_core.network import Network, VNetRegistry

from .basic_stack import BasicStack


class NetworkPlanStack(BasicStack):
    """Describe validated networks using the built-in Terraform data resource."""

    def __init__(self, scope: Construct, ns: str, config: type[BasicTfConf]):
        super().__init__(scope, ns, config)
        network = Network(self.ns, self.config.NETWORK_CIDR)
        registry = VNetRegistry(network)
        parent = self.data_record("network", network.cidr)
        for row in self.config.NETWORK_SUBNETS:
            subnet = Network(row["name"], row["cidr"])
            registry.register(subnet)
            self.data_record(subnet.name, subnet.cidr, parent)
