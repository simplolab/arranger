from hashlib import sha256

from cdk8s import Chart, JsonPatch

from arranger_core.context import Service
from ._basic_service import BasicService


class ReleaseBoard(BasicService):
    """Serve the release board using the CNPG read-write endpoint."""

    def __init__(self, scope: Chart, config: Service):
        super().__init__(scope, config)
        settings = config.parameters
        postgres = settings["postgres"]
        source = config.name + "-source"
        self.object(
            source,
            "v1",
            "ConfigMap",
            {"data": {"board.py": settings["source"]}},
        )
        container = self.container(
            command=["sh", "-ec"],
            args=[
                "python -m pip install --disable-pip-version-check --no-cache-dir "
                "--target /tmp/deps 'psycopg[binary]==3.3.4' && "
                "exec python -B /board/board.py"
            ],
            ports=[{"name": "http", "containerPort": 8080}],
            env=[
                {"name": "BOARD_ENVIRONMENT", "value": config.environment},
                {"name": "PYTHONPATH", "value": "/tmp/deps"},
                {"name": "PGSSLMODE", "value": "require"},
                {"name": "PGHOST", "value": postgres + "-rw"},
                *[
                    {
                        "name": variable,
                        "valueFrom": {
                            "secretKeyRef": {"name": postgres + "-app", "key": key}
                        },
                    }
                    for variable, key in [
                        ("PGUSER", "username"),
                        ("PGPASSWORD", "password"),
                        ("PGDATABASE", "dbname"),
                    ]
                ],
            ],
            readinessProbe={
                "httpGet": {"path": "/healthz", "port": "http"},
                "timeoutSeconds": 4,
            },
            volumeMounts=[{"name": "source", "mountPath": "/board", "readOnly": True}],
            resources={
                "requests": {"cpu": "50m", "memory": "64Mi"},
                "limits": {"memory": "192Mi"},
            },
            securityContext={
                "allowPrivilegeEscalation": False,
                "runAsNonRoot": True,
                "runAsUser": 10001,
                "capabilities": {"drop": ["ALL"]},
            },
        )
        deployment = self.deployment(container, settings["replicas"])
        deployment.add_json_patch(
            JsonPatch.add(
                "/spec/template/metadata/annotations",
                {
                    "arranger.dev/source-sha256": sha256(
                        settings["source"].encode()
                    ).hexdigest()
                },
            ),
            JsonPatch.add(
                "/spec/template/spec/volumes",
                [{"name": "source", "configMap": {"name": source}}],
            ),
            JsonPatch.add("/spec/template/spec/automountServiceAccountToken", False),
            JsonPatch.add(
                "/spec/template/spec/securityContext",
                {"seccompProfile": {"type": "RuntimeDefault"}},
            ),
        )
        self.http_service(8080)
