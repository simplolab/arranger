"""Where a service's arranger config lives on each environment.

The environment class sets `ALL_SERVICES` and overrides. The service config
file is the nested class that wins lookup there: the environment's own
override or the one inherited from the cluster file. Only the file is kept.
"""

from __future__ import annotations

from typing import Any


def config_sources(rows: list[dict[str, Any]]) -> dict[str, dict[str, str | None]]:
    """`{env: {environment, service}}` file paths. An empty environment is omitted."""

    out: dict[str, dict[str, str | None]] = {}
    for row in rows:
        environment = row.get("environment_config_file") or None
        service = row.get("service_config_file") or None
        if environment or service:
            out[row["environment_name"]] = {"environment": environment, "service": service}
    return out
