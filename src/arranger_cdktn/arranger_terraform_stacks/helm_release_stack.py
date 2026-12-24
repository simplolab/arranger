"""Install a tenant-wide platform operator from a Helm chart."""

import json

from cdktn import TerraformResource
from constructs import Construct

from arranger_conf import BasicTfConf

from .basic_stack import BasicStack


class HelmReleaseStack(BasicStack):
    """Own a Helm release with connection settings supplied by the cluster stack."""

    def __init__(self, scope: Construct, ns: str, config: type[BasicTfConf]):
        super().__init__(scope, ns, config)
        self.add_override(
            "terraform.required_providers.helm",
            {"source": "hashicorp/helm", "version": "3.3.0"},
        )
        self.add_override(
            "provider.helm",
            {
                "kubernetes": {
                    "config_path": config.HELM_CONFIG_PATH,
                    "config_context": config.HELM_CONFIG_CONTEXT,
                }
            },
        )
        release = TerraformResource(
            self,
            "release",
            terraform_resource_type="helm_release",
            lifecycle=self.lifecycle_policy(),
        )
        settings = dict(config.HELM_RELEASE)
        if "values" in settings:
            settings["values"] = [json.dumps(settings["values"], sort_keys=True)]
        for field, value in settings.items():
            release.add_override(field, value)
