"""Connection pool wiring."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from .config import Settings


def build_pool(settings: Settings) -> ConnectionPool:
    return ConnectionPool(
        conninfo=settings.database_url,
        min_size=settings.pool_min_size,
        max_size=settings.pool_max_size,
        max_idle=settings.pool_max_idle_seconds,
        kwargs={
            "row_factory": dict_row,
            "options": f"-c statement_timeout={settings.statement_timeout_ms}",
        },
        open=False,
    )


@contextmanager
def cursor(pool: ConnectionPool) -> Iterator:
    with pool.connection() as connection:
        # The API holds a read-only role, but the transaction flag also stops an
        # accidental write from ever reaching the journal.
        connection.read_only = True
        with connection.cursor() as cur:
            yield cur
