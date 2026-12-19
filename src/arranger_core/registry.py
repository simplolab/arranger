"""Framework-owned catalogs corresponding to VALID_STACKS and valid_services."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from importlib import import_module
from typing import Any


@dataclass(frozen=True)
class ConstructDefinition:
    """Resolve a trusted module:Class entry or an explicitly supplied class."""

    construct: type | str
    defaults: Mapping[str, Any] = field(default_factory=dict)
    implementations: Mapping[str, type] = field(default_factory=dict)
    depends_on: tuple[str, ...] = ()

    def dependencies(self, configured: tuple[str, ...]) -> tuple[str, ...]:
        return tuple(dict.fromkeys((*self.depends_on, *configured)))

    def implementation(self, scope: str) -> type:
        if scope in self.implementations:
            return self.implementations[scope]
        if isinstance(self.construct, type):
            return self.construct
        module_name, separator, name = self.construct.partition(":")
        if not separator or not module_name or not name:
            raise ValueError(f"Expected module:Class, got {self.construct!r}.")
        module = import_module(module_name)
        base = getattr(module, name, None)
        if not isinstance(base, type):
            raise ValueError(f"Missing construct class {self.construct!r}.")
        prefix = "".join(part.capitalize() for part in scope.split("-"))
        selected = getattr(module, prefix + name, base)
        if not isinstance(selected, type) or not issubclass(selected, base):
            raise ValueError(f"{prefix}{name} must extend {name}.")
        return selected


@dataclass(frozen=True)
class Registries:
    stacks: Mapping[str, ConstructDefinition]
    services: Mapping[str, ConstructDefinition]


def builtin_registries() -> Registries:
    from arranger_cdk8s.registry import valid_services
    from arranger_cdktn.registry import VALID_STACKS

    return Registries(stacks=VALID_STACKS, services=valid_services())
