from collections.abc import Mapping
from typing import Any

from cdk8s import ApiObject, Chart, JsonPatch
from constructs import Construct

from arranger_core.context import Service


class BasicService(Construct):
    """Resource factories shared by service implementations."""

    DEPENDS_ON = ()
    dependency_checks = ()
    readiness = ()

    def __init__(self, scope: Chart, config: Service):
        super().__init__(scope, config.name)
        self.config = config
        self.labels = {"app.kubernetes.io/name": config.name}

    def object(
        self, name: str, api_version: str, kind: str, fields: Mapping[str, Any]
    ) -> ApiObject:
        resource = ApiObject(
            self,
            kind + "-" + name,
            api_version=api_version,
            kind=kind,
            metadata={"name": name, "labels": self.labels},
        )
        resource.add_json_patch(
            *(JsonPatch.add("/" + key, value) for key, value in fields.items())
        )
        return resource

    def pod(self, container: dict) -> dict:
        return {
            "metadata": {"labels": self.labels},
            "spec": {"containers": [container]},
        }

    def deployment(self, container: dict, replicas: int) -> ApiObject:
        return self.object(
            self.config.name,
            "apps/v1",
            "Deployment",
            {
                "spec": {
                    "replicas": replicas,
                    "selector": {"matchLabels": self.labels},
                    "template": self.pod(container),
                }
            },
        )

    def container(self, **fields: Any) -> dict:
        return {
            "name": self.config.name,
            "image": self.config.parameters["image"],
            **fields,
        }

    def http_service(self, port: int) -> None:
        self.object(
            self.config.name,
            "v1",
            "Service",
            {
                "spec": {
                    "selector": self.labels,
                    "ports": [{"port": port, "targetPort": "http"}],
                }
            },
        )

    def cron_job(self, container: dict, schedule: str) -> None:
        template = self.pod(container)
        template["spec"]["restartPolicy"] = "Never"
        self.object(
            self.config.name,
            "batch/v1",
            "CronJob",
            {
                "spec": {
                    "schedule": schedule,
                    "jobTemplate": {"spec": {"template": template}},
                }
            },
        )
