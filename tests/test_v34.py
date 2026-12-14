import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.main import create_app
from app.services import collect_v3 as collect
from app.services.feature_pipeline_v3 import from_snapshot
from app.services.prediction_v3 import predict_row
from app.services.model_loader import load_v34
from diagnose_v3 import coverage

URL = "https://example.org/"
UTC = "2026-01-01T00:00:00Z"
DNS = {"A": dict(status="ok", count=1, ttl=120)}


def sample(html=None, network=True):
    page = dict(body=html, status=200, content_type="text/html", history=[]) if html else None
    return from_snapshot(URL, UTC, page=page, records=DNS if network else None)


class TransportTests(unittest.TestCase):
    def test_public_only(self):
        for ip in ["::1", "fd00::1", "fe80::1", "::ffff:127.0.0.1", "127.0.0.1",
                   "169.254.169.254", "10.1.2.3", "2002:7f00:1::", "224.0.0.1"]:
            self.assertFalse(collect.public_ip(collect.ip_address(ip)))

    def test_mixed_dns_and_ipv6_retry(self):
        pool = MagicMock()
        response = MagicMock(status=200, headers={"Content-Type": "text/html"})
        response.stream.return_value = [b"<p>OK</p>"]
        pool.__enter__.return_value.urlopen.side_effect = [
            collect.urllib3.exceptions.ConnectTimeoutError(), response]
        ips = [list(map(collect.ip_address, values)) for values in [
            ["127.0.0.1", "93.184.216.34"], ["::1", "2606:4700:4700::1111"]]]
        with patch.object(collect, "resolve"), patch.object(collect, "addresses", side_effect=ips), \
                patch.object(collect.urllib3, "HTTPSConnectionPool", return_value=pool) as factory:
            self.assertEqual(collect.get(URL, collect.monotonic()+15)["body"], "<p>OK</p>")
        self.assertEqual([call.args[0] for call in factory.call_args_list],
                         ["93.184.216.34", "2606:4700:4700::1111"])
        for call in factory.call_args_list:
            self.assertEqual(call.kwargs["assert_hostname"], "example.org")

    def test_no_retry_denied(self):
        pool = MagicMock()
        send = pool.__enter__.return_value.urlopen
        send.return_value.status = 403
        with patch.object(collect, "resolve"), patch.object(collect, "addresses",
                return_value=list(map(collect.ip_address, ["93.184.216.34","93.184.216.35"]))), \
                patch.object(collect.urllib3, "HTTPSConnectionPool", return_value=pool):
            with self.assertRaisesRegex(collect.CollectionError, "http_403"):
                collect.get(URL, collect.monotonic()+15)
        send.assert_called_once()


class PreviewTests(unittest.TestCase):
    def test_missing_vs_zero(self):
        shell = sample("<div></div><script src='/a.js'></script>")
        self.assertEqual(shell.features["NoOfImage"], 0)
        result = predict_row(shell, v34=True)
        self.assertEqual(result["configuration"], "network")
        self.assertNotIn("html", result["inputs"])
        self.assertEqual(result["verdict"], "review")
        self.assertEqual(predict_row(sample("<p>News</p>"), v34=True)["configuration"], "main")
        self.assertEqual(predict_row(shell)["configuration"], "main")

    def test_auxiliary_is_not_verdict(self):
        for row, role in [(sample(), "network"), (sample("<p>Text</p>", False), "page")]:
            result = predict_row(row, v34=True)
            self.assertEqual(result["configuration"], role)
            self.assertEqual(result["model_version"], "3.4.0")
            self.assertEqual(result["explanation_method"], "TreeSHAP")
            self.assertEqual(result["verdict"], "review")
            self.assertFalse(result["binary_alert"])
            self.assertIsNone(result["prediction"])
            self.assertTrue(result["preliminary"])
            self.assertEqual(sum(g["total"] for g in result["inputs"].values()), result["feature_count"])

    def test_url_alone(self):
        with self.assertRaises(ValueError):
            load_v34("url")
        for html in [None, "<script>init()</script>"]:
            self.assertEqual(predict_row(sample(html, False), v34=True)["verdict"], "insufficient_data")

    def test_live_contract(self):
        row = sample()
        row.quality["html_status"] = "http_403"
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, PHISHSHIELD_DB=tmp+"/history.db"), \
                patch.object(collect, "observe_public", return_value=row) as fetch, \
                TestClient(create_app(True)) as client:
            health = client.get("/api/health").json()
            self.assertEqual(set(health["models"]), {"main","page","network"})
            result = client.post("/api/v3/predict-url", json={"url":URL}).json()
            fetch.assert_called_once()
            self.assertEqual(result["baseline"]["verdict"], "insufficient_data")
            self.assertEqual(result["collection"]["html"], "http_403")
            res = client.post("/api/history/check", json={"url":URL}).json()
            self.assertNotIn("baseline", res)
            history = client.get("/api/history").json()
            self.assertEqual(len(history), 1)
            self.assertEqual(history[0]["mode"], "v3.4-network")
            self.assertIsNone(history[0]["prediction"])

    def test_coverage(self):
        summary = coverage([dict(phishing_probability=0, verdict="below"),
                            dict(phishing_probability=.4, verdict="review"), {}, {"error":"timeout"}])
        self.assertEqual((summary["score_rate"], summary["decision_rate"]), (.5, .25))

    def test_paired_metrics(self):
        from analysis.v34.verify import summarize
        summary = summarize([(0, predict_row(sample(), v34=True)),
                             (1, predict_row(sample(None, False), v34=True))])
        self.assertEqual(summary["score_rate"], .5)
        self.assertEqual(summary["decision_rate"], 0)
        self.assertEqual(summary["reviews"], 1)
        self.assertEqual(summary["detection_rate"], 0)
