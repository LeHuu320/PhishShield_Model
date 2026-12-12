import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from analysis.feature_selection import ROOT, ALL_FEATURE_COLUMNS, build, indexed, write


class FeatureSelectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.config = build()

    def test_partition(self):
        self.assertEqual([r["feature"] for r in self.rows], ALL_FEATURE_COLUMNS)
        groups = self.config["by_action"]
        self.assertCountEqual(sum(groups.values(), []), ALL_FEATURE_COLUMNS)
        self.assertEqual(len(set(ALL_FEATURE_COLUMNS)), 66)
        self.assertFalse(self.config["deployment_ready"])
        self.assertEqual(self.config["v3_candidate_pool"],
                         [n for n in ALL_FEATURE_COLUMNS if n not in groups["DROP_CANDIDATE"]])
        for row in self.rows:
            self.assertTrue(row["reason"] and row["next_check"] and row["group_requirement"])
            self.assertTrue(.5 <= float(row["train_auc"]) <= 1)

    def test_evidence(self):
        rows = {r["feature"]: r for r in self.rows}
        self.assertEqual(rows["CharContinuationRate"]["compared"], "0")
        self.assertEqual(rows["NoOfExternalRef"]["exact_rate"], "")
        self.assertEqual(rows["NoOfExternalRef"]["decision"], "ABLATION")
        self.assertEqual(rows["AverageTTL"]["csv_missing"], 45595)
        self.assertIn("CNAMERecordCount=1.00000000", rows["HasCNAME"]["train_high_rho"])
        for excluded in self.config["v2_ablation_exclusions"].values():
            self.assertTrue(set(excluded) <= set(ALL_FEATURE_COLUMNS))
            self.assertEqual(len(set(excluded)), len(excluded))

    def test_reject_duplicates(self):
        with self.assertRaises(ValueError):
            indexed([{"feature": "a"}] * 2, ["a"])

    def test_committed_outputs(self):
        with tempfile.TemporaryDirectory() as folder, redirect_stdout(None):
            write(Path(folder))
            for name in ("config/feature_candidates.json", "results/audit/feature_decision_matrix.csv"):
                self.assertEqual((ROOT / name).read_bytes(), (Path(folder) / name).read_bytes())
