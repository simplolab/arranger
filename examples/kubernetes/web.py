from arranger_core.configuration import ServiceConfig

SERVICE = ServiceConfig(
    parameters={"image": "nginx:1.28-alpine", "port": 80, "replicas": 2},
)
