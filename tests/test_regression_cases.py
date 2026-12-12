"""Kiểm tra bộ hồi quy đã đóng băng mà không tải lại website."""
import hashlib
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import pandas as pd

from backend.scripts.evaluate_regression_cases import (
    CASES, FULL, HTML_DOM, RESULTS, V2, OUT, evaluate, variants,
)


class RegressionTests(unittest.TestCase):
    def test_inputs(self):
        cases = pd.read_csv(CASES)
        self.assertEqual(cases.url.nunique(), 8)
        self.assertTrue(cases.expected.eq(1).all())
        backend, snapshot, short = dict(variants(RESULTS)).values()
        self.assertEqual(backend.shape, (8, 66))
        self.assertTrue(backend[HTML_DOM].isna().all().all())
        self.assertFalse(snapshot[HTML_DOM].isna().any().any())
        other = [k for k in FULL if k not in HTML_DOM]
        pd.testing.assert_frame_equal(backend[other], snapshot[other], check_dtype=False)
        pd.testing.assert_frame_equal(snapshot[HTML_DOM], short[HTML_DOM])
        self.assertTrue((snapshot.URLLength - short.URLLength).eq(1).all())

    def test_models(self):
        reference = pd.read_csv(OUT / "model_comparison.csv")
        for row in pd.read_csv(RESULTS / "models.csv").itertuples():
            path = V2 / "phishshield_main_model_v2.joblib"
            if row.code != "D":
                path = RESULTS / "models" / f"{row.code}.joblib"
                match = reference[(reference.config == row.code) &
                                  (reference.model == row.algorithm) &
                                  (reference.indicator == (row.code != "G")) &
                                  (reference["mode"] == "selected")].iloc[0]
                self.assertEqual((row.threshold, row.validation_fp, row.validation_fn),
                                 (match.threshold, match.fp, match.fn))
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), row.sha256)

    def test_offline_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            shutil.copytree(RESULTS / "models", folder / "models")
            for source in ("backend", "snapshot"):
                shutil.copy(RESULTS / f"{source}_vectors.csv", folder)
            with patch("requests.sessions.Session.request", side_effect=AssertionError) as request:
                evaluate(folder)
                request.assert_not_called()
            for name, size in [("models", 6), ("predictions", 144), ("shap_top8", 1152)]:
                actual = pd.read_csv(folder / f"{name}.csv")
                self.assertEqual(len(actual), size)
                keys = [k for k in ("scenario", "case", "code", "rank") if k in actual]
                self.assertFalse(actual.duplicated(keys).any())
                pd.testing.assert_frame_equal(actual, pd.read_csv(RESULTS / f"{name}.csv"),
                                              atol=1e-5, rtol=1e-5)
