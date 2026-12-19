"""Use the same metadata schema as the View API."""

from importlib.resources import files
import os

SQL = files("arranger_metadata").joinpath("sql")


def connect():
    import psycopg

    url = os.environ.get("ARRANGER_METADATA_WRITER_URL")
    if not url:
        raise ValueError(
            "Set ARRANGER_METADATA_WRITER_URL to the project's PostgreSQL database."
        )
    return psycopg.connect(url, connect_timeout=5)


def query(name):
    return SQL.joinpath(name + ".sql").read_text(encoding="utf-8")


def migrate(cursor):
    # Serialize schema changes and catalog snapshots on this database.
    cursor.execute("SELECT pg_advisory_xact_lock(1897656572, 1)")
    for statement in query("bootstrap").split("-- statement"):
        cursor.execute(statement)
    cursor.execute("SELECT version FROM arranger_metadata.schema_migrations")
    applied = {row[0] for row in cursor.fetchall()}
    for path in sorted(SQL.joinpath("migrations").iterdir(), key=lambda p: p.name):
        if not path.name.endswith(".sql"):
            continue
        version = int(path.name.split("_", 1)[0])
        if version in applied:
            continue
        for statement in path.read_text(encoding="utf-8").split("-- statement"):
            cursor.execute(statement)
        cursor.execute(
            "INSERT INTO arranger_metadata.schema_migrations (version) VALUES (%s)",
            (version,),
        )
