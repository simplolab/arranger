"""Runtime configuration read from the environment."""

from __future__ import annotations

import os
from dataclasses import dataclass
from urllib.parse import quote

DEFAULT_DATABASE = "arranger_metadata"
DEFAULT_SCHEMA = "arranger_metadata"


def _int_env(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or raw == "":
        return default
    return int(raw)


def _database_url() -> str:
    url = os.environ.get("ARRANGER_METADATA_DATABASE_URL")
    if url:
        return url

    missing = [name for name in ("PG_HOST", "PG_USER", "PG_PASSWORD") if not os.environ.get(name)]
    if missing:
        raise RuntimeError(
            "Database configuration is incomplete: set ARRANGER_METADATA_DATABASE_URL "
            f"or the PG_* set (missing {', '.join(missing)})."
        )

    user = quote(os.environ["PG_USER"], safe="")
    password = quote(os.environ["PG_PASSWORD"], safe="")
    host = os.environ["PG_HOST"]
    port = _int_env("PG_PORT", 5432)
    database = os.environ.get("PG_DATABASE") or DEFAULT_DATABASE
    sslmode = os.environ.get("PG_SSLMODE") or "require"
    return (
        f"postgresql://{user}:{password}@{host}:{port}/{database}"
        f"?sslmode={sslmode}&connect_timeout=5"
    )


@dataclass(frozen=True)
class Settings:
    database_url: str
    pool_min_size: int
    pool_max_size: int
    pool_max_idle_seconds: int
    statement_timeout_ms: int
    default_limit: int
    max_limit: int
    cors_origins: tuple[str, ...]
    environment_name: str
    display_timezone: str
    max_stats_days: int
    stalled_after_minutes: int
    k8s_states_bucket: str | None
    stand_environments: tuple[str, ...]
    stand_ttl_days: int
    control_plane_url: str | None = None
    control_plane_token: str | None = None

    @classmethod
    def from_env(cls) -> "Settings":
        origins = os.environ.get("API_CORS_ORIGINS", "")
        bucket = os.environ.get("K8S_STATES_BUCKET") or None
        stands = os.environ.get("API_STAND_ENVIRONMENTS", "")
        control_plane_url = os.environ.get("ARRANGER_CONTROL_PLANE_URL") or None
        control_plane_token = os.environ.get("ARRANGER_CONTROL_PLANE_READ_TOKEN") or None
        if bool(control_plane_url) != bool(control_plane_token):
            raise RuntimeError(
                "ARRANGER_CONTROL_PLANE_URL and "
                "ARRANGER_CONTROL_PLANE_READ_TOKEN must be set together"
            )
        return cls(
            database_url=_database_url(),
            pool_min_size=_int_env("API_POOL_MIN_SIZE", 1),
            pool_max_size=_int_env("API_POOL_MAX_SIZE", 4),
            pool_max_idle_seconds=_int_env("API_POOL_MAX_IDLE_SECONDS", 600),
            statement_timeout_ms=_int_env("API_STATEMENT_TIMEOUT_MS", 10_000),
            default_limit=_int_env("API_DEFAULT_LIMIT", 50),
            max_limit=_int_env("API_MAX_LIMIT", 500),
            cors_origins=tuple(o.strip() for o in origins.split(",") if o.strip()),
            environment_name=os.environ.get("ENV_NAME", "local"),
            display_timezone=os.environ.get("API_DISPLAY_TIMEZONE") or "UTC",
            max_stats_days=_int_env("API_MAX_STATS_DAYS", 365),
            # How long a run may sit in `running` before the feed treats it as a
            # job that died without writing its finish. Must match the same
            # threshold in arranger-view, which draws the badge.
            stalled_after_minutes=_int_env("API_STALLED_AFTER_MINUTES", 60),
            k8s_states_bucket=bucket,
            stand_environments=tuple(s.strip() for s in stands.split(",") if s.strip()),
            stand_ttl_days=_int_env("API_STAND_TTL_DAYS", 3),
            control_plane_url=control_plane_url,
            control_plane_token=control_plane_token,
        )
