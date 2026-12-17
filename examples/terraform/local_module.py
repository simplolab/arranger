from pathlib import Path

from arranger_cdktn.stacks import ModuleStack
from arranger_core.context import Stack

STACK = Stack(
    name="local-module",
    tenant="example",
    construct=ModuleStack,
    parameters={
        "source": str(Path(__file__).with_name("record_module").resolve()),
        "variables": {"name": "example"},
    },
)
