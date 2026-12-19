from arranger_core.configuration import ServiceConfig

SERVICE = ServiceConfig(
    parameters={
        "image": "busybox:1.37",
        "schedule": "15 * * * *",
        "args": ["/bin/sh", "-c", "echo scheduled check"],
    },
)
