import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import MagicMock, patch

import dns.exception
import dns.resolver
import pandas as pd
import requests

from analysis.build_dataset_v3 import FIXTURE, OUT, ROOT, build, load_dataset
from backend.app.services.feature_pipeline_v3 import (
    COLUMNS, DIGEST, GROUPS, SCHEMA, from_backend, from_snapshot, validate,
)


def samples():
    return [json.loads(line) for line in FIXTURE.read_text(encoding="utf-8").splitlines()]


def backend_input(sample):
    page = sample.get("page")
    params = {}
    if page:
        response = requests.Response()
        response.status_code = page["status"]
        response.encoding = "utf-8"
        response._content = page["body"].encode()
        response.headers["Content-Type"] = page["content_type"]
        history = page["history"]
        response.url = history[-1][1] if history else sample["url"]
        params.update(response=response, history=history)
    errors = {"no_data": dns.resolver.NoAnswer, "timeout": dns.exception.Timeout,
              "no_nameservers": dns.resolver.NoNameservers, "nxdomain": dns.resolver.NXDOMAIN}
    answers = {}
    for key, item in sample.get("records", {}).items():
        if item["status"] == "ok":
            answer = MagicMock()
            answer.__len__.return_value = item["count"]
            answer.rrset.ttl = item["ttl"]
            answers[key] = answer
        else:
            answers[key] = errors[item["status"]]()
    return from_backend(sample["url"], sample["utc"], rdap=sample.get("rdap"),
                        answers=answers, **params)


class PipelineV3Tests(unittest.TestCase):
    def test_schema(self):
        schema = json.loads((ROOT / "config/feature_schema_v3.json").read_text())
        self.assertEqual(schema, dict(SCHEMA, sha256=DIGEST))
        self.assertEqual(len(set(COLUMNS)), 56)
        self.assertEqual([len(group) for group in GROUPS.values()], [18, 24, 7, 7])
        self.assertFalse({"label", "case", "utc", "RDAPSuccess", "DNSSuccess"} & set(COLUMNS))

    def test_backend_snapshot_and_csv(self):
        x, targets = load_dataset(OUT, require_labels=False)
        with patch("socket.getaddrinfo", side_effect=AssertionError("offline")), \
             patch.object(requests.Session, "request", side_effect=AssertionError("offline")):
            for index, sample in enumerate(samples()):
                with self.subTest(case=sample["case"]):
                    live = backend_input(sample)
                    self.assertEqual(targets.loc[index, "case"], sample.pop("case"))
                    saved = from_snapshot(**sample)
                    self.assertEqual(saved, live)
                    self.assertEqual(tuple(x.columns), COLUMNS)
                    actual = tuple(None if pd.isna(v) else v for v in x.iloc[index])
                    self.assertEqual(actual, live.vector())

    def test_completeness(self):
        rows = [backend_input(s) for s in samples()]
        self.assertEqual([r.quality["available"] for r in rows], [56, 47, 18, 40, 18])
        self.assertEqual([r.quality["complete"] for r in rows], [True, False, False, False, False])
        self.assertEqual(rows[0].features["NoOfExternalRef"], 0)
        self.assertIsNone(rows[2].features["NoOfExternalRef"])
        self.assertEqual(rows[1].features["DomainExpirationDays"], -3)
        self.assertEqual(rows[1].features["NoOfURLRedirect"], 1)
        self.assertEqual(rows[2].quality["html_status"], "http_error")
        self.assertEqual(rows[4].quality["html_status"], "not_observed")

    def test_validation(self):
        row = backend_input(samples()[0])
        for key, value in [("URLLength", None), ("HasTitle", 2), ("NoOfJS", -1),
                           ("NumberOfIPv4", True), ("AverageTTL", float("nan")),
                           ("IsHTTPS", 1.0), ("LetterRatioInURL", 1.2)]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate({**row.features, key: value})
        with self.assertRaises(ValueError):
            validate(dict(reversed(row.features.items())))

    def test_redirect_alignment(self):
        sample = samples()[1]
        sample.pop("case")
        sample["page"]["final_url"] = "https://example.net"
        with self.assertRaises(ValueError):
            from_snapshot(**sample)
        sample["page"]["history"][0][0] = "https://example.net"
        with self.assertRaises(ValueError):
            from_snapshot(**sample)

    def test_root_spelling(self):
        response = requests.Response()
        response.status_code = 200
        response.url = "https://example.org/"
        response.headers["Content-Type"] = "text/html"
        response._content = b"<p>Test</p>"
        row = from_backend("https://example.org", samples()[0]["utc"], response=response, history=[])
        self.assertEqual(row.quality["observed"]["html"], 24)

    def test_missing_label_and_tampering(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)
            summary = build(FIXTURE, path)
            self.assertEqual(summary["labelled"], 0)
            with self.assertRaisesRegex(ValueError, "Nhãn"):
                load_dataset(path)
            with (path / "targets.csv").open("a") as f:
                f.write("6,extra,0")
            with self.assertRaisesRegex(ValueError, "mã băm"):
                load_dataset(path, require_labels=False)
            summary["version"] = "2"
            (path / "manifest.json").write_text(json.dumps(summary))
            with self.assertRaisesRegex(ValueError, "phiên bản"):
                load_dataset(path, require_labels=False)

    def test_labels_and_failed_rebuild(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)
            source = path / "source.jsonl"
            sample = samples()[0]
            source.write_text("\n".join(json.dumps(dict(sample, case=str(i), label=i)) for i in [0, 1]))
            build(source, path)
            x, targets = load_dataset(path)
            self.assertEqual(targets.label.tolist(), [0, 1])
            self.assertTrue(x.iloc[0].equals(x.iloc[1]))
            self.assertEqual(str(x.URLLength.dtype), "Int64")
            self.assertEqual(str(x.AverageTTL.dtype), "Float64")
            for bad in [json.dumps(sample) + "\n" + json.dumps(sample),
                        json.dumps(dict(sample, label=True)), ""]:
                source.write_text(bad)
                with self.assertRaises(ValueError):
                    build(source, path)
                self.assertTrue(load_dataset(path)[0].equals(x))
