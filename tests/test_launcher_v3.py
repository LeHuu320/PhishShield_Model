import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from starlette.testclient import TestClient

import run_v3


class LauncherTests(unittest.TestCase):
    def test_separate_environments(self):
        self.assertNotEqual(run_v3.SUPPORTED[(3, 12)], run_v3.SUPPORTED[(3, 14)])
        self.assertEqual(run_v3.ENV.name, run_v3.SUPPORTED[sys.version_info[:2]])

    def test_wrong_python_stops_before_install(self):
        with patch.object(run_v3, "PYTHON", Path(sys.executable)), \
                patch.object(sys, "argv", ["run_v3.py", "--setup", "--check"]), \
                patch.object(sys, "prefix", str(run_v3.ROOT)), \
                patch("run_v3.subprocess.check_output", return_value="3.11\n"), \
                patch("run_v3.setup") as setup:
            with self.assertRaisesRegex(RuntimeError, "3.11"):
                run_v3.main()
            setup.assert_not_called()

    def test_serves_ui_and_api(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(run_v3, "DIST", Path(folder)):
            with self.assertRaisesRegex(RuntimeError, "setup"):
                run_v3.local_app()
            assets = Path(folder) / "assets"
            assets.mkdir()
            (assets / "sample.js").write_text("true")
            (Path(folder) / "index.html").write_text("<main>V3</main>")
            app = run_v3.local_app()
            run_v3.check(app)
            with TestClient(app) as client:
                self.assertEqual(client.get("/").text, "<main>V3</main>")
                self.assertEqual(client.get("/assets/sample.js").text, "true")
                self.assertEqual(client.post("/api/predict-url", json={}).status_code, 404)
                with patch("app.api.routes.health.predict_row", return_value={"configuration": None}):
                    self.assertEqual(client.get("/api/health").status_code, 503)
            with patch("app.api.routes.health.predict_row", return_value={
                    "model_version": "3.0.0", "configuration": "url", "model_name": "old",
                    "feature_count": 18, "phishing_probability": .3,
                    "explanation_method": "TreeSHAP", "explanation": [{}]}):
                with self.assertRaisesRegex(RuntimeError, "Backend"):
                    run_v3.check(app)
