"""Service settings shared by demo environments."""

from pathlib import Path

from arranger_conf import BasicK8sConf, BasicServiceConf


class DemoCluster(BasicK8sConf):
    class CloudNativePostgres(BasicServiceConf):
        DATABASE = "board"
        INSTANCES = 1
        STORAGE = "1Gi"
        INIT_SQL = [
            "CREATE TABLE release (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,"
            " name text NOT NULL CHECK (char_length(name) BETWEEN 1 AND 100))",
            "ALTER TABLE release OWNER TO board",
        ]

    class ReleaseBoard(BasicServiceConf):
        IMAGE = "python:3.12-slim"
        POSTGRES = "postgres"
        SOURCE = (Path(__file__).resolve().parents[1] / "board.py").read_text()
