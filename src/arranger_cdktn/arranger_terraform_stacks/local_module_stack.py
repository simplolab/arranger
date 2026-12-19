from cdktn import TerraformHclModule
from constructs import Construct

from arranger_core.context import Stack

from .basic_stack import BasicStack


class ModuleStack(BasicStack):
    """Select an ordinary Terraform module and its variables from configuration."""

    def __init__(self, scope: Construct, config: Stack):
        super().__init__(scope, config)
        TerraformHclModule(
            self,
            "module",
            source=config.parameters["source"],
            variables=config.parameters["variables"],
        )
