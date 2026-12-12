import json
import unittest
from unittest.mock import patch

import pandas as pd

from analysis.v3.external import OUT, select, sha
from analysis.v3.train import metrics


class ExternalTests(unittest.TestCase):
    def test_group_exclusions(self):
        frame = pd.DataFrame({"url": ["https://" + h for h in
            ["a.example.org", "example.org", "example.net", "example.com", "other.org", "a.other.org"]],
            "label": [1, 0, 0, 1, 1, 1]})
        with patch("socket.getaddrinfo", side_effect=AssertionError):
            kept, size = select(frame, {"example.com"}, 1)
        self.assertEqual(size, {0: 1, 1: 1})
        self.assertTrue(set(kept.source_index).isdisjoint({0, 1, 3}))
        with self.assertRaises(ValueError):
            select(frame, {"example.com"}, 2)

    def test_reproduce_counts(self):
        table = pd.read_csv(OUT / "predictions.csv")
        manifest = pd.read_csv(OUT / "manifest.csv")
        meta = json.loads((OUT / "metadata.json").read_text())
        self.assertEqual(sha(OUT / "manifest.csv"), meta["manifest_sha256"])
        pd.testing.assert_frame_equal(manifest, table[manifest.columns])
        self.assertTrue(manifest.source_index.is_unique)
        self.assertEqual(manifest.label.value_counts().to_dict(), {0: 700, 1: 700})
        for row in pd.read_csv(OUT / "metrics.csv").itertuples():
            score = metrics(table.label, 1-table[row.model].to_numpy(), .5)
            for key in ["tp", "tn", "fp", "fn", "f1", "fpr", "accuracy", "recall"]:
                self.assertAlmostEqual(score[key], getattr(row, key))
        self.assertEqual(len(table.query("non_root and label == 1 and V3_url == 0")), 360)
