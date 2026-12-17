"""Common Kubernetes services for declarative project configuration."""

from collections.abc import Mapping
from typing import Any

from cdk8s import ApiObject, Chart, JsonPatch
from constructs import Construct

from arranger_core.context import Service


class BasicService(Construct):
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

    def deployment(self, container: dict, replicas: int) -> None:
        self.object(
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


class WebService(BasicService):
    """An HTTP Deployment and a matching ClusterIP Service."""

    def __init__(self, scope: Chart, config: Service):
        super().__init__(scope, config)
        params = config.parameters
        self.deployment(
            {
                "name": config.name,
                "image": params["image"],
                "ports": [{"name": "http", "containerPort": params["port"]}],
            },
            params["replicas"],
        )
        self.object(
            config.name,
            "v1",
            "Service",
            {
                "spec": {
                    "selector": self.labels,
                    "ports": [{"port": params["port"], "targetPort": "http"}],
                }
            },
        )


class WorkerService(BasicService):
    """A Deployment with application settings supplied by a ConfigMap."""

    def __init__(self, scope: Chart, config: Service):
        super().__init__(scope, config)
        params = config.parameters
        config_name = config.name + "-settings"
        self.object(config_name, "v1", "ConfigMap", {"data": params["settings"]})
        self.deployment(
            {
                "name": config.name,
                "image": params["image"],
                "args": params["args"],
                "envFrom": [{"configMapRef": {"name": config_name}}],
            },
            params["replicas"],
        )


class ScheduledJob(BasicService):
    """A CronJob with a configured execution schedule."""

    def __init__(self, scope: Chart, config: Service):
        super().__init__(scope, config)
        params = config.parameters
        template = self.pod(
            {"name": config.name, "image": params["image"], "args": params["args"]}
        )
        template["spec"]["restartPolicy"] = "Never"
        self.object(
            config.name,
            "batch/v1",
            "CronJob",
            {
                "spec": {
                    "schedule": params["schedule"],
                    "jobTemplate": {"spec": {"template": template}},
                }
            },
        )
