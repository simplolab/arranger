"""Local Kubernetes infrastructure and applications with independent lifecycles."""

from cdk8s import App
from cdktn import TerraformOutput, TerraformResource
from constructs import Construct

from arranger_cdk8s.manifests import service_chart
from arranger_core.context import Stack

from .stacks import BasicStack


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


class KubernetesAppStack(BasicStack):
    """Manage environment namespaces and the same objects as the CDK8s CLI."""

    def __init__(self, scope: Construct, config: Stack):
        super().__init__(scope, config)
        if not config.workloads:
            raise ValueError(
                "Select environments for the Kubernetes application stack."
            )
        self.add_override(
            "terraform.required_providers.kubernetes",
            {"source": "hashicorp/kubernetes", "version": "3.6.0"},
        )
        self.add_override(
            "provider.kubernetes",
            {
                "config_path": config.parameters["config_path"],
                "config_context": config.parameters["config_context"],
            },
        )
        app = App()
        for workload in config.workloads:
            environment = workload.environment
            namespace = TerraformResource(
                self,
                environment.name,
                terraform_resource_type="kubernetes_namespace_v1",
                lifecycle=self.lifecycle_policy(),
            )
            namespace.add_override("metadata", [{"name": environment.namespace}])
            chart = service_chart(app, environment, workload.services)
            for manifest in chart.to_json():
                name = manifest["metadata"]["name"]
                kind = manifest["kind"].lower()
                resource = TerraformResource(
                    self,
                    f"{environment.name}-{kind}-{name}",
                    terraform_resource_type="kubernetes_manifest",
                    depends_on=[namespace],
                    lifecycle=self.lifecycle_policy(),
                )
                resource.add_override("manifest", manifest)
