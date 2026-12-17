from arranger_cdk8s.services import WorkerService
from arranger_core.context import Service

SERVICE = Service(
    name="worker",
    environment="sandbox",
    construct=WorkerService,
    dependencies=("web",),
    parameters={
        "image": "busybox:1.37",
        "replicas": 1,
        "args": ["/bin/sh", "-ec", "while true; do printenv LOG_LEVEL; sleep 60; done"],
        "settings": {"LOG_LEVEL": "info"},
    },
)
