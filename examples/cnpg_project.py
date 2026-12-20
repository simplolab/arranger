"""One local cluster with separate database and application charts per stand."""

import os
from pathlib import Path

from arranger_conf import BasicTfConf
from arranger_core.configuration import (
    ClusterConfig,
    EnvironmentConfig,
    ProjectConfig,
    ServiceConfig,
)


class TfConf:
    class Demo(BasicTfConf):
        CLUSTER = "arranger-cnpg"
        ALL_STACKS = ["kind-cluster"]
        BACKEND = {"local": {"path": "terraform.tfstate"}}
        KIND_NODE_IMAGE = "kindest/node:v1.36.1"
        if os.getenv("ARRANGER_CNPG_USERNS") == "1":
            KIND_FEATURE_GATES = {"KubeletInUserNamespace": True}


PROJECT = ProjectConfig.from_tf_conf(
    TfConf,
    clusters=(
        ClusterConfig(
            "arranger-cnpg",
            service_defaults={
                "postgres": {
                    "database": "board",
                    "instances": 1,
                    "storage": "1Gi",
                    "init_sql": [
                        "CREATE TABLE release (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,"
                        " name text NOT NULL CHECK (char_length(name) BETWEEN 1 AND 100))",
                        "ALTER TABLE release OWNER TO board",
                    ],
                },
                "release-board": {
                    "image": "python:3.12-slim",
                    "postgres": "postgres",
                    "source": (Path(__file__).parent / "cnpg" / "board.py").read_text(),
                },
            },
        ),
    ),
    environments=(
        EnvironmentConfig(
            "preview", "demo", "preview", services=("postgres", "release-board")
        ),
        EnvironmentConfig(
            "review",
            "demo",
            "review",
            services=("postgres", "release-board"),
            service_overrides={
                "release-board": ServiceConfig(parameters={"replicas": 2})
            },
        ),
    ),
)
