from cdktn import TerraformResource
from constructs import Construct

from arranger_cdk8s.manifests import service_charts
from arranger_conf import BasicTfConf

from .basic_stack import BasicStack


class KubernetesAppStack(BasicStack):
    """Manage environment namespaces and the same objects as the CDK8s CLI."""

    def __init__(self, scope: Construct, ns: str, config: type[BasicTfConf]):
        super().__init__(scope, ns, config)
        if not self.config.WORKLOADS:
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
                "config_path": self.config.KUBERNETES_CONFIG_PATH,
                "config_context": self.config.KUBERNETES_CONFIG_CONTEXT,
            },
        )
        for workload in self.config.WORKLOADS:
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
