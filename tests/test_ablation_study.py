import unittest

import numpy as np
import pandas as pd
from sklearn.metrics import f1_score

from analysis.ablation_study import FULL, MODELS, OUT, configurations, select, sweep


class AblationTests(unittest.TestCase):
    def test_columns(self):
        cfg = configurations()
        self.assertEqual(list(map(len, cfg.values())), [19,47,38,66,65,63,62,60,65,65,64,61,59,56,46])
        self.assertEqual(cfg["D"], FULL)
        for key, ref in [("E","D"),("O","B"),("L","G")]:
            self.assertEqual(cfg[key], [f for f in cfg[ref] if f != "NoOfExternalRef"])
        for cols in cfg.values():
            self.assertEqual(cols, [f for f in FULL if f in cols])

    def test_threshold_ties_and_macro(self):
        y = np.array([0, 0, 0, 1, 1, 1, 1])
        p = np.array([.0, .395, .6, .2, .9, 1., .5], dtype=np.float32)
        results = sweep(y, p)
        for i in [0, 79, 100, 200]:
            row = results.loc[i]
            pred = (p < float(row.threshold)).astype(int)
            self.assertAlmostEqual(row.f1_macro, f1_score(y, pred, average="macro"))
            self.assertEqual(row.fp, ((y==1) & (pred==0)).sum())
            self.assertEqual(row.fn, ((y==0) & (pred==1)).sum())
        self.assertEqual(select(sweep(np.array([0,1]), np.array([.75, .2]))), 150)

    def test_validation_only(self):
        rows = pd.read_csv(OUT / "model_comparison.csv")
        self.assertEqual(len(rows), 81 * 3)
        self.assertEqual(set(rows.model), set(MODELS))
        self.assertEqual(set(rows["mode"]), {"selected", "fixed", "v2"})
        self.assertTrue((rows.fp+rows.tn == 26970).all())
        self.assertTrue((rows.fn+rows.tp == 20189).all())
        self.assertTrue((rows[rows["mode"]=="selected"].fpr <= .01).all())
        self.assertEqual(len(rows.drop_duplicates(["config","model","indicator","mode"])), len(rows))
        self.assertTrue((rows.inputs - rows["columns"] == 4 * (rows.indicator & ~rows.config.isin(["A","B","O"]))).all())
        self.assertEqual(len(pd.read_csv(OUT / "task07_cases.csv")), 81 * 6)

    def test_paired_changes(self):
        table = pd.read_csv(OUT / "paired_changes.csv")
        self.assertTrue((table.introduced - table.corrected == table.delta_errors).all())
        self.assertTrue((table.delta_fp + table.delta_fn == table.delta_errors).all())
        self.assertEqual(len(table[table.config == table.reference]), 12 * 3 * 3)
