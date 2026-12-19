from cdktn import TerraformResource
from constructs import Construct

from arranger_cdk8s.manifests import service_charts
from arranger_core.context import Stack

from .basic_stack import BasicStack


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
        for workload in config.workloads:
            environment = workload.environment
            namespace = TerraformResource(
                self,
                environment.name,
                terraform_resource_type="kubernetes_namespace_v1",
                lifecycle=self.lifecycle_policy(),
            )
            namespace.add_override("metadata", [{"name": environment.namespace}])
            for chart in service_charts(environment, workload.services):
                for manifest in chart.to_json():
                    self.add_manifest(environment.name, namespace, manifest)

    def add_manifest(
        self, environment: str, namespace: TerraformResource, manifest: dict
    ) -> None:
        name = manifest["metadata"]["name"]
        kind = manifest["kind"].lower()
        resource = TerraformResource(
            self,
            f"{environment}-{kind}-{name}",
            terraform_resource_type="kubernetes_manifest",
            depends_on=[namespace],
            lifecycle=self.lifecycle_policy(),
        )
        resource.add_override("manifest", manifest)
