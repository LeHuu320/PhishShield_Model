import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO

from diagnose_v3 import diagnose


class DiagnosticTests(unittest.TestCase):
    def check_report(self, fetch):
        with tempfile.TemporaryDirectory() as folder, redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            path = Path(folder)
            with patch("diagnose_v3.SITES", ("example.org", "example.net")):
                report = diagnose(8310, path, fetch)
            stored = json.loads(next(path.glob("*.json")).read_text(encoding="utf8"))
            self.assertEqual(report, stored)
            return stored

    def test_backend_not_started(self):
        def offline(port):
            raise ConnectionRefusedError()
        self.assertEqual(self.check_report(offline)["status"], "failed")

    def test_continue_after_timeout(self):
        def fetch(port, host=None):
            if host is None:
                return dict(status="healthy", version="3.3.0")
            if host == "example.org":
                raise TimeoutError()
            return dict(configuration="main", collection={"html":"ok"}, phishing_probability=0)
        result = self.check_report(fetch)
        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["main_count"], 1)
        self.assertIn("TimeoutError",result["results"][0]["error"])

    def test_old_backend(self):
        report = self.check_report(lambda port: dict(status="healthy", version="3.1.0"))
        self.assertEqual(report["results"], [])
        self.assertIn("3.3", report["error"])
