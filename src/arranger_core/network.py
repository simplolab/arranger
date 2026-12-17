"""Provider-independent network and subnet validation from the Arranger core."""

from dataclasses import dataclass
from ipaddress import ip_network


@dataclass(frozen=True)
class Network:
    name: str
    cidr: str

    @property
    def prefixlen(self) -> int:
        return ip_network(self.cidr).prefixlen

    @property
    def netmask(self) -> str:
        return str(ip_network(self.cidr).netmask)


class VNetRegistry:
    """Check that the subnets fit the parent network and do not overlap."""

    def __init__(self, base_network: Network):
        self.base_network = base_network
        self._base = ip_network(base_network.cidr)
        self._entries = {}

    def register(self, subnet: Network) -> None:
        if subnet.name in self._entries:
            raise ValueError(f"Duplicate subnet {subnet.name!r}.")
        network = ip_network(subnet.cidr)
        if network.version != self._base.version or not network.subnet_of(self._base):
            raise ValueError(
                f"{subnet.name}: {subnet.cidr} is not in {self.base_network.cidr}."
            )
        for name, existing in self._entries.items():
            if network.overlaps(existing):
                raise ValueError(
                    f"{subnet.name}: {subnet.cidr} overlaps with {name} ({existing})."
                )
        self._entries[subnet.name] = network
