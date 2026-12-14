import csv
import io
import json
import os
from contextlib import redirect_stdout
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
import diagnose_v3 as diagnostic

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"backend"))
from app.main import create_app
from app.services import collect_v3 as collect
from app.services.feature_pipeline_v3 import from_snapshot
from app.services.prediction_v3 import predict_row
from app.services.model_loader import load_v35
from app.services.rdap_dns_v3 import identities
from app.services.schema_v35 import PROFILES
from analysis.v35.verify import summarize


def sample(body, dns=True):
    return from_snapshot("https://example.org/#/home", "2026-12-01T12:00:00Z",
        records={"A":dict(status="ok",count=1,ttl=600)} if dns else None,
        page=dict(body=body,status=200,content_type="text/html",history=[]) if body else None)


class Tests(unittest.TestCase):
    def test_partial_observation_is_immutable(self):
        row = sample("<title>Portal</title><div></div><script></script>")
        self.assertTrue(row.quality["limited_content"])
        before = row.features.copy()
        result = predict_row(row, v35=True)
        self.assertEqual(result["configuration"], "main")
        self.assertEqual(result["verdict"], "review")
        self.assertIn("NoOfImage", result["quality"]["masked"])
        self.assertNotIn("HasTitle", result["quality"]["masked"])
        self.assertNotIn("NoOfJS", result["quality"]["masked"])
        self.assertEqual(row.features, before)
        self.assertEqual(predict_row(row,v34=True)["configuration"], "network")
        self.assertEqual(predict_row(sample("<p>News</p>"),v35=True)["quality"]["masked"], [])

    def test_feature_contracts(self):
        for role,row in [("main",sample("<p>OK</p>")),("network",sample(None)),
                         ("page",sample("<p>OK</p>",False))]:
            result = predict_row(row,v35=True)
            self.assertEqual(result["configuration"],role)
            self.assertEqual(result["explanation_method"],"TreeSHAP")
            self.assertEqual(sum(g["total"] for g in result["inputs"].values()),len(PROFILES[role]))
            self.assertNotIn("DomainUpdatedAgeDays",load_v35(role)["feature_columns"])
        self.assertIsNone(predict_row(sample(None,False),v35=True)["phishing_probability"])
        with self.assertRaises(ValueError):
            create_app(True,True)

    def test_same_observation_and_history(self):
        row = sample("<div></div><script>init()</script>")
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, PHISHSHIELD_DB=tmp+"/db"), \
                patch.object(collect, "observe_public",return_value=row) as fetch, \
                TestClient(create_app(v35=True)) as client:
            body = {"url":"https://example.org/#/home"}
            result = client.post("/api/v3/predict-url",json=body).json()
            fetch.assert_called_once_with(body["url"])
            self.assertEqual([result[k]["model_version"] for k in ("baseline","v34")],["3.3.0","3.4.0"])
            data = client.post("/api/history/check",json=body).json()
            self.assertNotIn("baseline", data)
            self.assertNotIn("v34", data)
            self.assertEqual(client.get("/api/history").json()[0]["mode"],"v3.5-main")

    def test_extended_targets_offline(self):
        self.assertGreaterEqual(len({identities("https://"+u)[1] for u in diagnostic.EXTENDED}),50)
        self.assertIn("dkmh.tdmu.edu.vn/#/home",diagnostic.EXTENDED)
        def fetch(port,host=None):
            if not host:
                return dict(version="3.5.0",status="healthy")
            r = dict(configuration="main",verdict="review",phishing_probability=.6,collection={})
            return dict(**r,baseline=r,v34=r)
        with tempfile.TemporaryDirectory() as tmp,redirect_stdout(io.StringIO()):
            res = diagnostic.diagnose(8312,Path(tmp),fetch,extended=True)
        for key in ("coverage","baseline_coverage","v34_coverage"):
            self.assertEqual(res[key]["total"],len(diagnostic.EXTENDED))
            self.assertEqual(res[key]["decision_rate"],0)

    def test_labels_and_counts(self):
        with (ROOT/"results/v35/external_manifest.csv").open() as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(set(r["filtered_index"] for r in rows)),6925)
        self.assertEqual(sum(r["label"]=="0" for r in rows),652)
        self.assertEqual(sum(r["paired"]=="True" for r in rows),2330)
        result = summarize([(0,predict_row(sample(None),v35=True)),(1,predict_row(sample(None,False),v35=True))])
        self.assertEqual(result["review_rate"],.5)
        self.assertIsNone(result["decision_accuracy"])
