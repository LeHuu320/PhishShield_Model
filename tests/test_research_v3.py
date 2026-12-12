from pathlib import Path
import sys
from threading import Event
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd
from fastapi.testclient import TestClient

from analysis.v3.calibrate import choose
from analysis.v3.dataset import group, deduplicate
from analysis.v3.splits import partition, load, PARTS
from analysis.v3.train import metrics
from backend.app.services.calibration_v3 import calibrated
from backend.app.services.model_loader import load_v3

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.api.routes import research_v3 as api
from app.main import app


class ResearchTests(unittest.TestCase):
    def test_conflicts(self):
        data = pd.DataFrame({"URL": ["a", "a", "b", "b", "c"], "label": [0, 1, 1, 1, 0]})
        clean, conflicts = deduplicate(data)
        self.assertEqual(conflicts, 2)
        self.assertEqual(list(clean.index), [2, 4])

    def test_precedence(self):
        self.assertEqual(group("https://dkmh.tdmu.edu.vn"), group("https://www.tdmu.edu.vn/"))
        groups = pd.Series(["one", "two", "one", "two", "three"])
        old = pd.Series(["test", "validation", "train", "test", "test"])
        result = partition(groups, old)
        self.assertEqual(result[0], "train")
        self.assertEqual(result[1], result[3])
        self.assertNotEqual(result[3], "test")
        self.assertEqual(result[4], "test")

    def test_committed_splits(self):
        frame = load()
        self.assertEqual(len(frame), 235370)
        self.assertEqual(frame.groupby("domain_id").split.nunique().max(), 1)
        self.assertEqual(set(frame.split), set(PARTS))
        self.assertTrue(frame.groupby("split").label.nunique().eq(2).all())

    def test_ties(self):
        p = np.array([.9, .5, .5, .1])
        y = np.array([0, 0, 1, 1])
        t = choose(y, p)
        self.assertGreater(t, .5)
        self.assertEqual(metrics(y, p, t)["fp"], 0)
        with self.assertRaises(ValueError):
            choose(y, np.ones(4)*.5)

    def test_calibration(self):
        params = load_v3("url")["calibration"]
        p = calibrated([0., .3, .7, 1.], params)
        self.assertTrue(np.isfinite(p).all())
        self.assertTrue((np.diff(p) > 0).all())


class APITests(unittest.TestCase):
    def setUp(self):
        api.clear_cache()
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.addCleanup(api.clear_cache)

    def post(self, url="https://example.org/"):
        return self.client.post("/api/v3/predict-url", json={"url": url})

    def test_cache_log_and_expiration(self):
        with patch.object(api, "predict_url", wraps=api.predict_url) as predict, \
             self.assertLogs(api.logger, level="INFO") as logs:
            one = self.post()
            self.assertEqual(one.status_code, 200)
            self.assertEqual(one.json(), self.post().json())
            self.assertEqual(predict.call_count, 1)
            with patch.object(api, "monotonic", return_value=10**12):
                self.assertEqual(self.post().status_code, 200)
            self.assertEqual(predict.call_count, 2)
        self.assertNotIn("example.org", str(logs.output))

    def test_invalid(self):
        self.assertEqual(self.post("ftp://example.org").status_code, 422)
        self.assertEqual(self.post(" ").status_code, 422)

    def test_timeout(self):
        event = Event()
        try:
            with patch.object(api, "TIMEOUT", .02), patch.object(api, "predict_url", side_effect=lambda _: event.wait(1)):
                self.assertEqual(self.post().status_code, 504)
                self.assertFalse(api._cache)
        finally:
            event.set()

    def test_busy(self):
        with patch.object(api._slots, "acquire", return_value=False):
            self.assertEqual(self.post().status_code, 503)

    def test_no_cache_on_abstention(self):
        with patch.object(api, "predict_url", return_value={"status": "inconclusive", "prediction": None}):
            self.assertEqual(self.post().json()["status"], "inconclusive")
            self.assertFalse(api._cache)


class MultiProfileTests(unittest.TestCase):
    def test_route_priority_with_stubs(self):
        import json
        from unittest.mock import MagicMock
        from analysis.build_dataset_v3 import FIXTURE
        from backend.app.services.feature_pipeline_v3 import from_snapshot
        from backend.app.services.prediction_v3 import predict_row
        from backend.app.services.model_loader import PROFILES
        data = json.loads(FIXTURE.read_text().splitlines()[0])
        data.pop("case")
        for expected in ["main", "network"]:
            if expected == "network":
                data.pop("page")
            pipe = MagicMock()
            pipe.predict_proba.return_value = np.array([[.8, .2]])
            model = dict(feature_columns=list(PROFILES[expected]), pipeline=pipe,
                         calibration={"slope": 1, "intercept": 0}, threshold=.5, model_name="stub")
            with patch("backend.app.services.prediction_v3.load_v3", return_value=model) as loader, \
                 patch("backend.app.services.prediction_v3.explain", return_value={}):
                result = predict_row(from_snapshot(**data))
            loader.assert_called_once_with(expected)
            self.assertEqual(result["configuration"], expected)
            self.assertEqual(result["prediction"], 0)
            self.assertEqual(tuple(pipe.predict_proba.call_args.args[0].columns), PROFILES[expected])
