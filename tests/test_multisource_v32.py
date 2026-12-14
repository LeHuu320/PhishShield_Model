import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import monotonic
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import dns.resolver
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.main import app
from app.services import collect_v3 as collect
from app.services.feature_pipeline_v3 import from_snapshot
from app.services.multisource_v3 import FULL, PROFILES, URL, HTML, NETWORK
from app.services.prediction_v3 import predict_row


def fixture():
    data = json.loads((ROOT/"tests/fixtures/pipeline_v3.jsonl").read_text(encoding="utf8").splitlines()[0])
    data.pop("case")
    return data


class Answers(list):
    rrset = SimpleNamespace(ttl=100)


class MultiTests(unittest.TestCase):
    def test_four_routes_and_66_columns(self):
        case = fixture()
        self.assertEqual([len(x) for x in (URL, HTML, NETWORK)], [19, 28, 19])
        for page, net, role in [(1,1,"main"),(1,0,"page"),(0,1,"network"),(0,0,"url")]:
            row = from_snapshot(case["url"],case["utc"],page=case["page"] if page else None,
                                rdap=case["rdap"] if net else None, records=case["records"] if net else None)
            self.assertEqual(tuple(row.full), FULL)
            self.assertEqual(len(row.full),66)
            if page and net:
                self.assertFalse(any(v is None for v in row.full.values()))
            result = predict_row(row)
            self.assertEqual(result["configuration"], role)
            self.assertEqual(result["explanation_method"], "TreeSHAP")
            self.assertEqual(sum(v["total"] for v in result["inputs"].values()), len(PROFILES[role]))
            self.assertEqual(result["binary_alert"], result["verdict"] == "alert")
            self.assertNotIn("NoOfExternalRef", PROFILES[role])

    def test_inputs_match_across_paths(self):
        case = fixture()
        x = predict_row(from_snapshot(**case))
        case["url"] += "users/example/profile?tab=details"
        self.assertEqual(x["phishing_probability"], predict_row(from_snapshot(**case))["phishing_probability"])

    def test_public_website_only(self):
        with patch.object(collect, "resolve", side_effect=AssertionError):
            for value in ("https://localhost/", "https://127.0.0.1/", "https://example.org:81",
                          "https://user:pw@example.org/", "https://[::1]/"):
                with self.assertRaises(ValueError):
                    collect.predict_public(value)
        with patch.object(collect,"resolve",return_value=Answers([SimpleNamespace(address="10.0.0.1")])), \
             patch.object(collect.urllib3,"HTTPSConnectionPool") as pool:
            self.assertIsNone(collect.get("https://example.org", monotonic()+2))
            pool.assert_not_called()

    def test_public_api_and_history(self):
        case = fixture()
        def resolve(host, kind):
            return Answers([SimpleNamespace(address="93.184.216.34")]) if kind == "A" else dns.resolver.NoAnswer()
        with TemporaryDirectory() as tmp, patch.dict(os.environ, PHISHSHIELD_DB=tmp+"/demo.db"), \
             patch.object(collect,"resolve",side_effect=resolve), \
             patch.object(collect,"get",side_effect=lambda url,deadline,rdap=False: case["rdap" if rdap else "page"]) as get, \
             TestClient(app) as client:
            body = {"url":case["url"]}
            api = "/api/v3/predict-url"
            self.assertEqual(client.post(api,json=body).json()["configuration"], "url")
            get.assert_not_called()
            self.assertEqual(client.post(api,json={**body,"collect_public":"true"}).status_code,422)
            body["collect_public"] = True
            res = client.post("/api/history/check",json=body).json()
            self.assertEqual(res["configuration"],"main")
            self.assertEqual(res["collection"]["rdap"],"ok")
            self.assertEqual(res["collection"]["dns"]["A"],"ok")
            self.assertEqual(res["collection"]["html"],"ok")
            self.assertEqual(client.get("/api/history").json()[0]["mode"], "v3.2-main")
            self.assertNotIn("body",res)
            get.side_effect = TimeoutError()
            self.assertEqual(client.post(api,json=body).json()["configuration"],"network")

    def test_health_checks_all_profiles(self):
        with TestClient(app) as client:
            data = client.get("/api/health").json()
            self.assertEqual(data["version"],"3.2.0")
            self.assertEqual(set(data["models"]),set(PROFILES))
            self.assertFalse(data["live_network_checked"])
