from cdktn import TerraformHclModule
from constructs import Construct

from arranger_conf import BasicTfConf

from .basic_stack import BasicStack


class ModuleStack(BasicStack):
    """Select an ordinary Terraform module and its variables from configuration."""

    def __init__(self, scope: Construct, ns: str, config: type[BasicTfConf]):
        super().__init__(scope, ns, config)
        TerraformHclModule(
            self,
            "module",
            source=self.config.MODULE_SOURCE,
            variables=self.config.MODULE_VARIABLES,
        )
