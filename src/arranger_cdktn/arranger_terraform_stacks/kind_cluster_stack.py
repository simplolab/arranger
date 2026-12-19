from cdktn import TerraformOutput, TerraformResource
from constructs import Construct

from arranger_core.context import Stack

from .basic_stack import BasicStack


class KindClusterStack(BasicStack):
    """Own a local kind cluster and publish its connection settings."""

    def __init__(self, scope: Construct, config: Stack):
        super().__init__(scope, config)
        if not config.cluster:
            raise ValueError("A kind cluster requires a physical cluster name.")
        self.add_override(
            "terraform.required_providers.kind",
            {"source": "tehcyx/kind", "version": "0.13.0"},
        )
        cluster = TerraformResource(
            self,
            "cluster",
            terraform_resource_type="kind_cluster",
            lifecycle=self.lifecycle_policy(),
        )
        cluster.add_override("name", config.cluster)
        cluster.add_override("wait_for_ready", True)
        cluster.add_override("node_image", config.parameters["node_image"])
        cluster.add_override("kubeconfig_path", '${abspath("kubeconfig")}')
        for field in ("kubeconfig_path", "context_name"):
            TerraformOutput(self, field, value=cluster.get_string_attribute(field))
