from cdk8s import Chart

from arranger_core.context import Service

from ._basic_service import BasicService


class WebService(BasicService):
    """An HTTP Deployment and a matching ClusterIP Service."""

    def __init__(self, scope: Chart, config: Service):
        super().__init__(scope, config)
        params = config.parameters
        self.deployment(
            self.container(ports=[{"name": "http", "containerPort": params["port"]}]),
            params["replicas"],
        )
        self.http_service(params["port"])
