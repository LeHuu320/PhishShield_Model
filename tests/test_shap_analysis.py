import unittest

import numpy as np
import pandas as pd

from analysis.historical_metrics import MODELS, OUT, merge_indicators, outcomes


class ShapTest(unittest.TestCase):
    def test_label_and_threshold(self):
        np.testing.assert_array_equal(outcomes(np.array([0, 0, 1, 1]), np.array([.4, .39, .4, .39]), .4),
                                      ["TP", "FN", "FP", "TN"])

    def test_signed_indicator(self):
        names = [str(i) for i in range(66)] + ["missingindicator_5"]
        x = np.ones((3, 67))
        x[:, -1] = -2
        merged = merge_indicators(x, names)
        np.testing.assert_array_equal(merged.sum(axis=1), x.sum(axis=1))
        self.assertTrue((merged[:, 5] == -1).all())

    def test_validation(self):
        summary = pd.read_csv(OUT / "shap_validation.csv").set_index("model")
        ref = pd.read_csv(OUT / "validation_baselines.csv").set_index("model")
        cases = pd.read_csv(OUT / "shap_cases.csv")
        self.assertCountEqual(summary.index, MODELS)
        for model, row in summary.iterrows():
            self.assertLess(row.max_error, 1e-5)
            self.assertEqual(row.TP + row.TN + row.FP + row.FN, ref.loc[model, "rows"])
            for error in ["FP", "FN"]:
                self.assertEqual(row[error], ref.loc[model, error.lower()])
                self.assertEqual(len(cases[(cases.model == model) & (cases.outcome == error)]), row[error])

    def test_groups(self):
        importance = pd.read_csv(OUT / "shap_importance.csv")
        groups = pd.read_csv(OUT / "shap_groups.csv")
        for model in MODELS:
            data = importance[importance.model == model]
            self.assertEqual(data.feature.nunique(), 66)
            self.assertAlmostEqual(data.share.sum(), 1)
            part = groups[(groups.model == model) & groups.group.isin(["URL", "HTML", "RDAP_DNS"])]
            np.testing.assert_allclose(part.groupby("segment").share.sum(), 1)
