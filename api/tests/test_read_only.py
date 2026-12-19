"""Public API invariants for installations without external integrations."""

from os import environ
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import create_app


class ReadOnlyApiTests(TestCase):
    def setUp(self):
        with patch.dict(
            environ, {"ARRANGER_METADATA_DATABASE_URL": "postgresql://localhost/unused"}, clear=True
        ):
            app = create_app(repository=object())
        self.client = self.enterContext(TestClient(app))

    def test_api_exposes_only_reads(self):
        paths = self.client.get("/api/openapi.json").json()["paths"]
        self.assertIn("/api/v1/terraform/stack-dependencies", paths)
        self.assertIn("/api/v1/operations", paths)
        for path, methods in paths.items():
            self.assertEqual(set(methods), {"get"}, path)
        self.assertEqual(self.client.post("/api/v1/control-plane/schedules").status_code, 405)

    def test_snapshot_lists_work_without_object_storage(self):
        self.assertEqual(
            self.client.get("/api/v1/k8s-states").json(), {"environments": {}, "errors": {}}
        )
        self.assertEqual(self.client.get("/api/v1/k8s-state?service=web").json(), [])
