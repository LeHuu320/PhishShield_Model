import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.main import app
from app.services.history import database


class HistoryTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = patch.dict(os.environ, PHISHSHIELD_DB=str(Path(tmp.name) / "history.sqlite3"))
        env.start()
        self.addCleanup(env.stop)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def record(self):
        result = self.client.post("/api/history/check?mode=v3",
            json={"url": "https://example.org/path?private=123"})
        self.assertTrue(result.json()["saved"])
        self.assertIn("HttpOnly", result.headers["set-cookie"])

    def test_isolation_and_delete(self):
        self.record()
        rows = self.client.get("/api/history").json()
        self.assertEqual(rows[0]["host"], "example.org")
        self.assertNotIn("private", str(rows))
        with TestClient(app) as other:
            self.assertEqual(other.get("/api/history").json(), [])
            self.assertEqual(other.delete("/api/history").json()["deleted"], 0)
        self.assertEqual(self.client.delete("/api/history").json()["deleted"], 1)
        self.assertEqual(self.client.get("/api/history").json(), [])

    def test_expiry_and_opt_in(self):
        self.client.post("/api/v3/predict-url", json={"url": "https://example.org/"})
        self.assertEqual(self.client.get("/api/history").json(), [])
        self.record()
        with database() as db:
            db.execute("UPDATE checks SET created=datetime('now','-31 days')")
        self.assertEqual(self.client.get("/api/history").json(), [])

    def test_admin(self):
        self.record()
        with patch.dict(os.environ, PHISHSHIELD_ADMIN_TOKEN=""):
            self.assertEqual(self.client.get("/api/admin/stats").status_code, 503)
        with patch.dict(os.environ, PHISHSHIELD_ADMIN_TOKEN="unit-test"):
            self.assertEqual(self.client.get("/api/admin/stats").status_code, 403)
            data = self.client.get("/api/admin/stats", headers={"Authorization": "Bearer unit-test"}).json()
            self.assertEqual((data["total"], data["url_model"]), (1, 1))
            self.assertNotIn("example.org", str(data))
