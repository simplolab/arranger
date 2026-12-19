from pathlib import Path

from arranger_core.configuration import StackConfig

STACK = StackConfig(
    parameters={
        "source": str(Path(__file__).with_name("record_module").resolve()),
        "variables": {"name": "example"},
    },
)
