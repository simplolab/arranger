"""Manage Kubernetes platform operators selected by the tenant."""

import json
from cdktn import TerraformResource
from constructs import Construct
from arranger_conf import BasicTfConf
from arranger_core.context import Readiness
from .basic_stack import BasicStack


class K8sOperatorStack(BasicStack):
    """Install the operators enabled in K8S_OPERATOR_STACK_CONFIG."""

    @staticmethod
    def provided_infra(config):
        operators = config.K8S_OPERATOR_STACK_CONFIG
        if "cnpg" not in operators:
            return {}
        return {
            "cnpg": (
                Readiness(
                    "crd", "Established", "clusters.postgresql.cnpg.io", timeout=120
                ),
                Readiness(
                    "deployment",
                    "rollout",
                    "cnpg-helm-cloudnative-pg",
                    operators["cnpg"]["namespace"],
                ),
            )
        }

    def __init__(self, scope: Construct, ns: str, config: type[BasicTfConf]):
        super().__init__(scope, ns, config)
        operators = config.K8S_OPERATOR_STACK_CONFIG
        unknown = set(operators) - {"cnpg"}
        if unknown:
            raise ValueError(
                f"Unknown Kubernetes operators: {', '.join(sorted(unknown))}."
            )
        if not operators:
            return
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
        if "cnpg" in operators:
            self._cnpg_helm_release(operators["cnpg"])

    def _cnpg_helm_release(self, settings: dict) -> None:
        release = TerraformResource(
            self,
            "cnpg",
            terraform_resource_type="helm_release",
            lifecycle=self.lifecycle_policy(),
        )
        for field, value in {
            "name": "cnpg-helm",
            "chart": "cloudnative-pg",
            "repository": "https://cloudnative-pg.github.io/charts",
            "version": settings["helm_chart_version"],
            "namespace": settings["namespace"],
            "create_namespace": True,
            "atomic": True,
            "wait": True,
            "values": [
                json.dumps(
                    {
                        "replicaCount": settings["replica_count"],
                        "resources": {
                            "requests": {"memory": "128Mi"},
                            "limits": {"memory": "1Gi"},
                        },
                    },
                    sort_keys=True,
                )
            ],
        }.items():
            release.add_override(field, value)
