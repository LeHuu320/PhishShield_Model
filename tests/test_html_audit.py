import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

from backend.scripts.audit_html_features import FEATURES, REFS, audit, validate


class HtmlAuditTest(unittest.TestCase):
    @patch("requests.sessions.Session.request", side_effect=AssertionError("Không được gọi mạng"))
    def test_offline(self, request):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            row = dict.fromkeys(FEATURES, 0)
            row.update(URL="https://example.org", Title="example", HasTitle=1,
                       DomainTitleMatchScore=50, label=1, NoOfExternalRef=5)
            source = out / "test.csv"
            pd.DataFrame([row, dict(row, label=0, Title="0", HasTitle=0,
                                    DomainTitleMatchScore=0, NoOfExternalRef="")]).to_csv(source, index=False)
            audit(source, out)
            stats = pd.read_csv(out / "html_feature_statistics.csv").set_index(["feature", "group"])
            self.assertEqual(len(stats), 84)
            self.assertEqual(stats.loc[REFS[0], "all"].missing, 1)
            self.assertEqual(stats.loc[REFS[0], "all"]["median"], 5)
            titles = pd.read_csv(out / "html_title_comparison.csv")
            part = titles[(titles.group == "all") & (titles.feature == "DomainTitleMatchScore")]
            self.assertEqual(part.matches.tolist(), [1, 2])
            self.assertEqual(part.positive_match_rate.tolist(), [0, 1])
            meta = json.loads((out / "html_metadata.json").read_text())
            self.assertEqual(meta["title_zero"], 1)
            bins = pd.read_csv(out / "html_reference_bins.csv")
            self.assertEqual(bins.query("group == 'all' and bucket == '1–5'")["count"].sum(), 1)
            request.assert_not_called()

    def test_reject_invalid_label(self):
        with self.assertRaises(ValueError):
            validate(pd.DataFrame({"label": [2]}))
