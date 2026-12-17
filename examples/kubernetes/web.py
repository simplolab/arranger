from arranger_cdk8s.services import WebService
from arranger_core.context import Service

SERVICE = Service(
    name="web",
    environment="sandbox",
    construct=WebService,
    parameters={"image": "nginx:1.28-alpine", "port": 80, "replicas": 2},
)
