from arranger_core.configuration import ServiceConfig

SERVICE = ServiceConfig(
    dependencies=("web",),
    parameters={
        "image": "busybox:1.37",
        "replicas": 1,
        "args": ["/bin/sh", "-ec", "while true; do printenv LOG_LEVEL; sleep 60; done"],
        "settings": {"LOG_LEVEL": "info"},
    },
)
