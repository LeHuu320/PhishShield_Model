import json
import unittest
from unittest.mock import patch

from analysis.build_dataset_v3 import FIXTURE
from backend.app.services.feature_pipeline_v3 import from_snapshot
from backend.app.services.model_loader import load_v3, PROFILES
from backend.app.services.quality_v3 import assess


def sample(index=0, drop_page=False):
    data = json.loads(FIXTURE.read_text(encoding="utf-8").splitlines()[index])
    data.pop("case")
    if drop_page:
        data.pop("page", None)
    return from_snapshot(**data)


class QualityTests(unittest.TestCase):
    def test_eligibility(self):
        self.assertEqual(assess(None)["status"], "unavailable")
        self.assertEqual(assess(sample())["eligible"], ["main"])
        self.assertEqual(assess(sample(drop_page=True))["eligible"], ["network"])
        self.assertEqual(assess(sample(1))["eligible"], ["main"])
        self.assertEqual(assess(sample(2))["groups"]["html"], "unavailable")
        self.assertEqual(assess(sample(4))["available"], 18)

    def test_invalid_metadata(self):
        row = sample()
        row.features["DomainAgeDays"] = None
        with self.assertRaises(ValueError):
            assess(row)

    def test_registry(self):
        self.assertEqual([len(cols) for cols in PROFILES.values()], [37, 18, 23])
        for role in ("main", "network", "page"):
            self.assertEqual(tuple(load_v3(role)["feature_columns"]), PROFILES[role])
            self.assertNotIn("NoOfExternalRef", PROFILES[role])
        with self.assertRaises(ValueError):
            load_v3("url")
        with self.assertRaises(ValueError):
            load_v3("other")


class RoutingTests(unittest.TestCase):
    def test_fallback_and_abstention(self):
        from backend.app.services.prediction_v3 import predict_row
        self.assertEqual(predict_row(None)["status"], "inconclusive")
        with patch("backend.app.services.prediction_v3.load_v3", return_value=None) as loader:
            empty = predict_row(sample())
            self.assertIsNone(empty["prediction"])
            self.assertEqual([c.args[0] for c in loader.call_args_list], ["main"])
        self.assertEqual(predict_row(sample())["configuration"], "main")
        self.assertEqual(empty["verdict"], "unavailable")

    def test_url_alone_never_scored(self):
        from backend.app.services.prediction_v3 import predict_row
        with patch("backend.app.services.prediction_v3.load_v3") as loader:
            result = predict_row(sample(4))
            loader.assert_not_called()
        self.assertEqual(result["verdict"], "insufficient_data")
        self.assertIsNone(result["phishing_probability"])


class ExplanationTests(unittest.TestCase):
    def test_shap_sum(self):
        from scipy.special import expit
        from backend.app.services.prediction_v3 import predict_row
        result = predict_row(sample())
        self.assertEqual(result["explanation_method"], "TreeSHAP")
        items = result["explanation"]
        self.assertEqual(len(items), 8)
        total = result["base_value"] + result["other_contributions"] + sum(i["contribution"] for i in items)
        self.assertAlmostEqual(1-expit(total), result["raw_phishing_probability"], places=5)
        self.assertTrue(all(not i["imputed"] for i in items))

    def test_imputation(self):
        import numpy as np
        import pandas as pd
        from backend.app.services.explain_v3 import explain
        bundle = load_v3("main")
        frame = pd.DataFrame([dict.fromkeys(bundle["feature_columns"], np.nan)])
        raw = bundle["pipeline"].predict_proba(frame)[0, 0]
        items = explain(bundle, frame, raw)["explanation"]
        self.assertTrue(all(i["imputed"] and i["observed"] is None for i in items))
        self.assertTrue(all(np.isfinite(i["input_used"]) for i in items))
