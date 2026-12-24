"""Public API invariants for installations without external integrations."""

from os import environ
from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch

from httpx import ASGITransport, AsyncClient

from app.main import create_app


class ReadOnlyApiTests(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        with patch.dict(
            environ,
            {"ARRANGER_METADATA_DATABASE_URL": "postgresql://localhost/unused"},
            clear=True,
        ):
            app = create_app(repository=object())
        await self.enterAsyncContext(app.router.lifespan_context(app))
        self.client = await self.enterAsyncContext(
            AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver")
        )

    async def test_api_exposes_only_reads(self):
        paths = (await self.client.get("/api/openapi.json")).json()["paths"]
        self.assertIn("/api/v1/terraform/stack-dependencies", paths)
        self.assertIn("/api/v1/operations", paths)
        for path, methods in paths.items():
            self.assertEqual(set(methods), {"get"}, path)
        self.assertEqual(
            (await self.client.post("/api/v1/control-plane/schedules")).status_code, 405
        )

    async def test_snapshot_lists_work_without_object_storage(self):
        self.assertEqual(
            (await self.client.get("/api/v1/k8s-states")).json(),
            {"environments": {}, "errors": {}},
        )
        self.assertEqual(
            (await self.client.get("/api/v1/k8s-state?service=web")).json(), []
        )
