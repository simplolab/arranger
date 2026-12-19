from cdk8s import Chart

from arranger_core.context import Service

from ._basic_service import BasicService


class ScheduledJob(BasicService):
    """A CronJob with a configured execution schedule."""

    def __init__(self, scope: Chart, config: Service):
        super().__init__(scope, config)
        params = config.parameters
        self.cron_job(self.container(args=params["args"]), params["schedule"])
