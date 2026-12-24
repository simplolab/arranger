from urllib.parse import urlsplit
import yaml

from cdktn import TerraformOutput, TerraformResource
from constructs import Construct

from arranger_conf import BasicTfConf

from .basic_stack import BasicStack


class KindClusterStack(BasicStack):
    """Own a local kind cluster and publish its connection settings."""

    @staticmethod
    def kubernetes_target(stack, directory):
        return directory / "kubeconfig", f"kind-{stack.cluster}"

    @staticmethod
    def validate_kubernetes_target(path, context):
        config = yaml.safe_load(path.read_text())
        contexts = [
            item["context"] for item in config["contexts"] if item["name"] == context
        ]
        if len(contexts) != 1:
            raise ValueError("Expected the generated kind context.")
        (cluster,) = [
            item["cluster"]
            for item in config["clusters"]
            if item["name"] == contexts[0]["cluster"]
        ]
        endpoint = urlsplit(cluster["server"])
        if (
            endpoint.scheme != "https"
            or endpoint.hostname != "127.0.0.1"
            or not endpoint.port
        ):
            raise ValueError("Expected a loopback kind cluster.")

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
