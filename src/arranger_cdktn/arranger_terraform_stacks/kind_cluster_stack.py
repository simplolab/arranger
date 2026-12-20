from cdktn import TerraformOutput, TerraformResource
from constructs import Construct

from arranger_conf import BasicTfConf

from .basic_stack import BasicStack


class KindClusterStack(BasicStack):
    """Own a local kind cluster and publish its connection settings."""

    def __init__(self, scope: Construct, ns: str, config: type[BasicTfConf]):
        super().__init__(scope, ns, config)
        if not self.config.CLUSTER:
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
        cluster.add_override("name", self.config.CLUSTER)
        cluster.add_override("wait_for_ready", True)
        cluster.add_override("node_image", self.config.KIND_NODE_IMAGE)
        cluster.add_override("kubeconfig_path", '${abspath("kubeconfig")}')
        if feature_gates := getattr(self.config, "KIND_FEATURE_GATES", None):
            cluster.add_override(
                "kind_config",
                [
                    {
                        "kind": "Cluster",
                        "api_version": "kind.x-k8s.io/v1alpha4",
                        "feature_gates": feature_gates,
                    }
                ],
            )
        for field in ("kubeconfig_path", "context_name"):
            TerraformOutput(self, field, value=cluster.get_string_attribute(field))
