from arranger_cdk8s.services import ScheduledJob
from arranger_core.context import Service

SERVICE = Service(
    name="scheduled",
    environment="sandbox",
    construct=ScheduledJob,
    parameters={
        "image": "busybox:1.37",
        "schedule": "15 * * * *",
        "args": ["/bin/sh", "-c", "echo scheduled check"],
    },
)
