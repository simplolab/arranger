"""Arranger View API: read-only HTTP surface over the ARRANGER metadata database."""

from __future__ import annotations

from contextlib import ExitStack, asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from psycopg.errors import QueryCanceled

from . import __version__
from .config import Settings
from .control_plane import ControlPlaneReader
from .db import build_pool
from .k8s_state import S3K8sStateStore
from .repository import MetadataRepository
from .routers import catalog, control_plane, health, invocations, operations, stats


def create_app(
    settings: Settings | None = None,
    repository: MetadataRepository | None = None,
    k8s_state_store: object | None = None,
    control_plane_reader: ControlPlaneReader | None = None,
) -> FastAPI:
    """Build the app. Passing a repository skips pool creation (used by tests)."""
    settings = settings or Settings.from_env()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.settings = settings
        with ExitStack() as stack:
            reader = control_plane_reader
            if reader is None and settings.control_plane_url and settings.control_plane_token:
                reader = ControlPlaneReader(settings.control_plane_url, settings.control_plane_token)
                stack.callback(reader.close)
            app.state.control_plane_reader = reader
            store = k8s_state_store
            if store is None and settings.k8s_states_bucket:
                store = S3K8sStateStore(settings.k8s_states_bucket)
            app.state.k8s_state_store = store
            if repository is None:
                pool = build_pool(settings)
                pool.open()
                stack.callback(pool.close)
                app.state.repository = MetadataRepository(
                    pool, stalled_after_minutes=settings.stalled_after_minutes
                )
            else:
                app.state.repository = repository
            yield

    app = FastAPI(
        title="Arranger View API",
        description="Read-only view of the ARRANGER metadata catalog and operation events.",
        version=__version__,
        lifespan=lifespan,
        # The nginx in front of the View proxies only `/api`, so the schema has
        # to live under that prefix to be reachable at all.
        openapi_url="/api/openapi.json",
        docs_url="/api/docs",
    )

    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=list(settings.cors_origins),
            allow_methods=["GET"],
            allow_headers=["*"],
        )

    @app.exception_handler(QueryCanceled)
    async def query_too_slow(request: Request, exc: QueryCanceled) -> JSONResponse:
        """`statement_timeout` is a filter too wide for the journal, not a server fault."""
        return JSONResponse(
            status_code=503,
            headers={"Retry-After": "30"},
            content={
                "detail": (
                    "The query took too long. Narrow the days window or the filters "
                    "and try again."
                )
            },
        )

    app.include_router(health.router)
    app.include_router(catalog.router)
    app.include_router(operations.router)
    app.include_router(invocations.router)
    app.include_router(stats.router)
    app.include_router(control_plane.router)
    return app
