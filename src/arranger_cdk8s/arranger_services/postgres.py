from cdk8s import Chart

from arranger_core.context import Service
from ._basic_service import BasicService


class CloudNativePostgres(BasicService):
    """Provision persistent PostgreSQL with an operator-generated app role."""

    def __init__(self, scope: Chart, config: Service):
        super().__init__(scope, config)
        settings = config.parameters
        self.object(
            config.name,
            "postgresql.cnpg.io/v1",
            "Cluster",
            {
                "spec": {
                    "instances": settings["instances"],
                    "enableSuperuserAccess": False,
                    "storage": {"size": settings["storage"]},
                    "bootstrap": {
                        "initdb": {
                            "database": settings["database"],
                            "owner": settings["database"],
                            "postInitApplicationSQL": settings["init_sql"],
                        }
                    },
                }
            },
        )
