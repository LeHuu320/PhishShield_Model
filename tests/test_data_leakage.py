import unittest

import pandas as pd

from analysis.data_leakage_audit import SPLITS, align, overlap, separation


class LeakageTests(unittest.TestCase):
    def test_manifest_order_and_duplicates(self):
        sizes = dict.fromkeys(SPLITS, 1)
        m = pd.DataFrame({"row_index": [2, 0, 1], "split": SPLITS})
        self.assertEqual(align(m, 3, sizes).tolist(), ["validation", "test", "train"])
        m.loc[0, "row_index"] = 0
        with self.assertRaises(ValueError):
            align(m, 3, sizes)

    def test_shared_keys_and_rows(self):
        keys = pd.Series(["a", "a", "b", "a", "b"])
        splits = pd.Series(["train", "train", "validation", "test", "test"])
        result = overlap(keys, splits)
        self.assertEqual(result["train_test"], dict(keys=1, left_rows=2, right_rows=1))
        self.assertEqual(result["train_validation"]["keys"], 0)

    def test_rank_auc(self):
        labels = pd.Series([0, 0, 1, 1])
        self.assertEqual(separation(pd.Series([1, 1, 0, 0]), labels), 1)
        self.assertEqual(separation(pd.Series([1, 1, 1, 1]), labels), .5)
        self.assertEqual(separation(pd.Series([0, None, 0, 1]), labels), .75)
