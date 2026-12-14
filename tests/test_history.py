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
        collect = patch("app.api.routes.research_v3.predict_public", return_value=dict(
            configuration="page", prediction=1, phishing_probability=.01))
        collect.start()
        self.addCleanup(collect.stop)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def record(self):
        result = self.client.post("/api/history/check",
            json={"url": "https://example.org/path?private=123"})
        self.assertTrue(result.json()["saved"])
        self.assertIn("HttpOnly", result.headers["set-cookie"])

    def test_old_scores_keep_their_version(self):
        self.record()
        with database() as db:
            db.execute("UPDATE checks SET mode='v3.2-main', score=0.83, prediction=0")
        self.record()
        with database() as db:
            db.execute("UPDATE checks SET mode='v3.3-main', score=0.15 WHERE mode='v3.4-page'")
        self.record()
        rows = self.client.get("/api/history").json()
        self.assertEqual([(r["mode"], r["score"]) for r in rows],
                         [("v3.4-page", .01), ("v3.3-main", .15), ("v3.2-main", .83)])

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

    def test_expiry_and_stateless_diagnostics(self):
        self.client.post("/api/v3/predict-url", json={"url": "https://example.org/"})
        self.assertEqual(self.client.get("/api/history").json(), [])
        self.record()
        with database() as db:
            db.execute("UPDATE checks SET created=datetime('now','-31 days')")
        self.assertEqual(self.client.get("/api/history").json(), [])

    def test_admin_removed(self):
        self.assertEqual(self.client.get("/api/admin/stats").status_code, 404)

    def test_storage_failure_preserves_result(self):
        with patch("app.services.history.save", side_effect=OSError):
            data = self.client.post("/api/history/check", json={"url": "example.org"}).json()
        self.assertFalse(data["saved"])
        self.assertEqual(data["phishing_probability"], .01)
