import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import pandas as pd

from backend.scripts.audit_feature_parity import ALL_CHECKS, audit


class ParityTest(unittest.TestCase):
    def test_missing_and_group_totals_across_chunks(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)
            source = output / "sample.csv"
            row = dict.fromkeys(ALL_CHECKS, 0)
            row.update(URL="https://example.com", Title="", label=1,
                       CharContinuationRate=1, URLLength=18)
            pd.DataFrame([row, dict(row, label=0, URLLength=20),
                          dict(row, URL=""), dict(row, URLLength="")]).to_csv(source, index=False)
            with redirect_stdout(None):
                audit(source, output, chunksize=1)
            report = pd.read_csv(output / "url_feature_parity.csv", dtype={"group": str})
            data = report.set_index(["feature", "group"])
            self.assertEqual(len(data), 57)
            length = data.loc["URLLength", "all"]
            self.assertEqual(length.compared, 2)
            self.assertEqual(length.mae, 1)
            self.assertEqual(length.exact_rate, 0.5)
            self.assertEqual(data.loc["URLLength", "0"].mismatches, 1)
            self.assertEqual(data.loc["URLLength", "1"].exact_rate, 1)
            self.assertTrue(pd.isna(data.loc["CharContinuationRate", "all"].mae))
            meta = json.loads((output / "feature_parity_metadata.json").read_text())
            self.assertEqual(meta["invalid_url_rows"], 1)
