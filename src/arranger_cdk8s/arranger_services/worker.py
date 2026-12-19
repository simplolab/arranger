from cdk8s import Chart

from arranger_core.context import Service

from ._basic_service import BasicService


class WorkerService(BasicService):
    """A Deployment with application settings supplied by a ConfigMap."""

    def __init__(self, scope: Chart, config: Service):
        super().__init__(scope, config)
        params = config.parameters
        config_name = config.name + "-settings"
        self.object(config_name, "v1", "ConfigMap", {"data": params["settings"]})
        self.deployment(
            self.container(
                args=params["args"], envFrom=[{"configMapRef": {"name": config_name}}]
            ),
            params["replicas"],
        )
