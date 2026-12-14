import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import pandas as pd
from fastapi.testclient import TestClient

from analysis.v3.dataset import ROOT, sha
from analysis.v3.profile_v3 import extract, FIELDS, load_baseline
from backend.app.services.prediction_v3 import verdict
from backend.app.services.calibration_v3 import calibrated

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.main import app


class ReleaseTests(unittest.TestCase):
    def test_only_v3(self):
        with TestClient(app) as client:
            for path in ("/api/predict", "/api/predict-url"):
                self.assertEqual(client.post(path, json={}).status_code, 404)
            body = {"url": "https://example.org"}
            self.assertEqual(client.post("/api/history/check?mode=v2", json=body).status_code, 422)
            models = client.get("/api/health").json()["models"]
            self.assertEqual(set(models), {"main", "page", "network"})
            self.assertEqual({m["version"] for m in models.values()}, {"3.2.0"})

    def test_boundaries(self):
        self.assertEqual(verdict(.8, .2, .8), "alert")
        self.assertEqual(verdict(.2, .2, .8), "review")
        self.assertEqual(verdict(.19, .2, .8), "below")

    def test_structure(self):
        plain = extract("https://example.org")
        self.assertEqual(plain, extract("http://www.example.org:80/"))
        self.assertEqual(plain, extract("https://example.org:443/"))
        deep = extract("https://example.org/user/profile?id=10020&tab=summary")
        self.assertEqual(deep["PathDepth"], 2)
        self.assertGreater(deep["QueryLength"], 0)
        self.assertEqual(deep["HostDigits"], 0)
        self.assertEqual(tuple(deep), FIELDS)
        self.assertNotIn("NoOfExternalRef", FIELDS)
        self.assertNotIn("IsHTTPS", FIELDS)

    def test_parity(self):
        bundle = load_baseline()
        self.assertEqual(sha(ROOT / "results/v31/baseline/url.joblib"),
                         json.loads((ROOT / "results/v31/training.json").read_text())["sha256"])
        with patch("socket.getaddrinfo", side_effect=AssertionError):
            for name in ("legitimate_websites", "deep_links"):
                cases = pd.read_csv(ROOT / f"tests/regression/{name}.csv")
                frame = pd.DataFrame([extract(u) for u in cases.url])
                scores = calibrated(bundle["pipeline"].predict_proba(frame)[:, 0], bundle["calibration"])
                self.assertTrue(all(v < bundle["threshold"] for v in scores))

    def test_external_evidence(self):
        report = ROOT / "results/v31"
        old = pd.read_csv(ROOT / "results/external/manifest.csv")
        fresh = pd.read_csv(report / "fresh_manifest.csv")
        self.assertTrue(set(old.source_index).isdisjoint(fresh.source_index))
        self.assertEqual(fresh.label.value_counts().to_dict(), {0: 1000, 1: 1000})
        table = pd.read_csv(report / "external.csv")
        segments = pd.read_csv(report / "segments.csv")
        for row in table.itertuples():
            data = segments[(segments.version == row.version) & (segments["sample"] == row.sample)]
            for parts in (["path", "root"], ["1-49", "50-99", "100+"]):
                subset = data[data.segment.isin(parts)]
                self.assertEqual((subset.fp.sum(), subset.tp.sum()), (row.fp, row.tp))
