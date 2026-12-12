import unittest

import numpy as np
import pandas as pd
from sklearn.metrics import f1_score
from analysis.feature_importance_v2 import metrics, parent, permute, OUT, MODELS, REPEATS


class FeatureImportanceTest(unittest.TestCase):
    def test_metrics_label_zero_and_threshold(self):
        y = np.array([0, 1, 0, 1, 0])
        p = np.array([.4, .2, .3, .7, .9])
        score = metrics(y, p, .4)
        self.assertEqual((score["fp"], score["fn"]), (1, 1))
        self.assertAlmostEqual(score["f1_macro"], f1_score(y, [0, 1, 1, 0, 0], average="macro"))

    def test_indicator_and_feature_move_together(self):
        self.assertEqual(parent("missingindicator_AverageTTL"), "AverageTTL")
        x = np.array([[10, 2, 0], [20, 4, 1]])
        result = permute(x, [0, 2], np.array([1, 0]))
        np.testing.assert_array_equal(result, [[20, 2, 1], [10, 4, 0]])
        self.assertEqual(x[0, 0], 10)

    def test_outputs(self):
        native = pd.read_csv(OUT / "feature_importance_comparison.csv")
        repeats = pd.read_csv(OUT / "permutation_repeats.csv")
        base = pd.read_csv(OUT / "validation_baselines.csv").set_index("model")
        for name in MODELS:
            raw = native[native.model == name]
            features = raw[raw.scope == "feature"]
            self.assertEqual(features.feature.nunique(), 66)
            self.assertAlmostEqual(features.importance.sum(), 1)
            groups = raw[raw.feature.isin(["URL", "HTML", "RDAP_DNS"])]
            self.assertAlmostEqual(groups.importance.sum(), 1)
            part = repeats[repeats.model == name]
            self.assertEqual(len(part), 71 * REPEATS)
            self.assertTrue(part.groupby("feature").repeat.nunique().eq(REPEATS).all())
            np.testing.assert_allclose(part.f1_macro + part.f1_drop, base.loc[name, "f1_macro"])
