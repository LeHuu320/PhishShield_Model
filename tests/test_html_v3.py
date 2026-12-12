import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import requests

from analysis.html_v3 import ROOT, export_candidates, read_csv
from backend.app.services.html_features_v3 import (
    CANDIDATES, COLUMNS, extract_html_features_v3, from_response, observe_url_v3,
)

URL = "https://dkmh.tdmu.edu.vn/"


def parse(html, **kwargs):
    return extract_html_features_v3(URL, html, **kwargs)


class HtmlV3Tests(unittest.TestCase):
    def test_links_and_sibling_sites(self):
        result = parse('''<a href="/news"></a><a href="#section"></a>
            <area href="//portal.tdmu.edu.vn/"><a href="https://other.edu.vn/">
            <a href="https://other.edu.vn/"><a><a href=""><a href="#">
            <a href="mailto:test@example.org"><a href="tel:123"><a href="https://[">''')
        f = result.features
        self.assertEqual((f["NoOfSelfRef"], f["NoOfExternalRef"], f["NoOfEmptyRef"],
                          result.ignored_refs), (3, 2, 3, 3))

    def test_base_and_form(self):
        f = parse('<base href="https://example.org/"><form action="data"></form>'
                  '<a href="next"></a><a href="//m.facebook.com"></a>').features
        self.assertEqual(f["NoOfExternalRef"], 2)
        self.assertEqual(f["HasExternalFormSubmit"], 1)
        self.assertEqual(f["HasSocialNet"], 1)
        self.assertEqual(parse('<base href="https://example.org/"><form></form>').features[
            "HasExternalFormSubmit"], 0)

    def test_history(self):
        steps = [("https://example.com", "https://tdmu.edu.vn/"), ("https://tdmu.edu.vn/", URL)]
        f = parse("<html></html>", history=steps).features
        self.assertEqual((f["NoOfURLRedirect"], f["NoOfSelfRedirect"]), (2, 1))
        self.assertIsNone(parse("<p>ok").features["NoOfURLRedirect"])
        self.assertEqual(parse("<p>ok", history=[]).features["NoOfURLRedirect"], 0)

    @patch("backend.app.services.html_dom_feature_extractor._safe_fetch",
           side_effect=requests.Timeout)
    def test_fetch_error(self, fetch):
        obs = observe_url_v3(URL)
        fetch.assert_called_once()
        self.assertEqual(obs.status, "fetch_error")
        self.assertTrue(all(value is None for value in obs.features.values()))

    def test_missing(self):
        for body, kwargs, reason in [(None, {}, "empty"), ("  ", {}, "empty"),
                                     ("oops", {}, "no_tags"), ("<p>", {"status": 503}, "http_error"),
                                     ("<p>", {"content_type": "text/plain"}, "not_html")]:
            obs = parse(body, **kwargs)
            self.assertEqual(obs.status, reason)
            self.assertEqual(obs.features, dict.fromkeys(COLUMNS))
        self.assertEqual(parse("<html></html>").features["NoOfExternalRef"], 0)

    def test_formatting(self):
        tags = ["<html>", "<title>TDMU</title>", "<p>abc</p>", "</html>"]
        a, b = [parse(sep.join(tags)).features for sep in ("", "\r\n")]
        self.assertEqual((a["LineOfCode"], b["LineOfCode"]), (1, 4))
        self.assertGreater(a["LargestLineLength"], b["LargestLineLength"])
        self.assertEqual(len(CANDIDATES), 24)
        self.assertEqual([a[k] for k in CANDIDATES], [b[k] for k in CANDIDATES])

    def test_title_and_metadata(self):
        f = extract_html_features_v3(URL + "h%E1%BB%8Dc/abc?ignore=1", '''
            <title>TDMU học</title><meta name="Description" content=" ">
            <meta name="robots" content="index"><meta name="viewport" content="device-width">
            <link rel="shortcut ICON" href="i"><link rel="stylesheet" href="/a"><style></style>''').features
        self.assertEqual(f["DomainTitleMatchScore"], 1)
        self.assertEqual(f["URLTitleMatchScore"], 2/3)
        self.assertEqual([f[k] for k in ("HasDescription", "Robots", "IsResponsive",
                                        "HasFavicon", "NoOfCSS")], [0, 1, 1, 1, 2])

    def test_controls_and_text(self):
        f = parse('''<input type="Hidden"><input type="Password"><button>Go</button>
            <p>© Banking display payroll</p><script>window.open("crypto");</script>
            <iframe></iframe><img src="a">''').features
        for col in ["HasHiddenFields", "HasPasswordField", "HasSubmitButton", "HasCopyrightInfo",
                    "Bank", "NoOfPopup", "NoOfJS", "NoOfiFrame", "NoOfImage"]:
            self.assertEqual(f[col], 1, col)
        self.assertEqual((f["Pay"], f["Crypto"]), (0, 0))

    def test_export_matches_backend_without_network(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(
                requests.Session, "request", side_effect=AssertionError("offline")):
            folder = Path(tmp)
            info = dict(url=URL, history=[], utc="2026-12-12T10:00:00Z", status=200,
                        encoding="utf-8", content_type="text/html")
            for key in ["A", "B"]:
                (folder / f"{key}.json").write_text(json.dumps(info))
            response = requests.Response()
            response._content = "<title>TDMU</title><p>đăng ký</p>".encode()
            response.encoding = "utf-8"
            response.status_code = 200
            response.headers["Content-Type"] = "text/html"
            (folder / "A.html").write_bytes(response.content)
            export_candidates(folder, folder)
            first, missing = read_csv(folder / "candidates.csv")
            online = from_response(response, [], URL)
            self.assertEqual([first[k] for k in CANDIDATES],
                             [str(online.features[k]) for k in CANDIDATES])
            self.assertEqual(missing["status"], "empty")
            self.assertTrue(all(missing[k] == "" for k in CANDIDATES))

    def test_recorded_samples(self):
        folder = ROOT / "results/html_v3"
        rows = read_csv(folder / "vectors.csv")
        candidates = read_csv(folder / "candidates.csv")
        self.assertEqual((len(rows), len(candidates)), (16, 8))
        for item in candidates:
            sample = next(r for r in rows if r["case"] == item["case"] and r["version"] == "v3")
            self.assertTrue(all(sample[k] == item[k] for k in CANDIDATES))
