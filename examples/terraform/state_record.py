from arranger_cdktn.stacks import DataStack
from arranger_core.context import Stack

STACK = Stack(
    name="state-record",
    tenant="example",
    construct=DataStack,
    parameters={"records": [{"name": "inventory", "value": "initial"}]},
)
