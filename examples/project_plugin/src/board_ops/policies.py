"""A project-owned CLI check using the resolved service settings."""

import json
import subprocess

from arranger_tasks import TaskCollection, TaskTarget

quality = TaskCollection("quality")


@quality.task(
    tool="jq", action="check-replicas", target="service", read_only=True, positional=[]
)
def check_replicas(ctx, minimum=1, *, target: TaskTarget):
    """Check the desired replica count without connecting to a cluster."""
    replicas = target.service.parameters["replicas"]
    print(
        f"{target.tenant.name}/{target.environment.name}/{target.service.name} replicas={replicas}",
        flush=True,
    )
    subprocess.run(
        ["jq", "-e", "--argjson", "minimum", str(minimum), ". >= $minimum"],
        input=json.dumps(replicas),
        text=True,
        check=True,
        stdout=subprocess.DEVNULL,
    )
