import unittest

import pandas as pd

from analysis.url_v3 import ROOT, transform
from backend.app.services.url_features_v3 import COLUMNS, extract_url_features_v3 as extract


class URLFeaturesV3Test(unittest.TestCase):
    def test_root_equivalence(self):
        cases = pd.read_csv(ROOT / "tests/regression/legitimate_websites.csv")
        for url in cases.url:
            with self.subTest(url=url):
                self.assertEqual(extract(url), extract(url.removesuffix("/")))
        self.assertEqual(extract(" HTTPS://WWW.Example.COM.:443/?x=1# "),
                         extract("https://example.com?x=1#"))
        self.assertEqual(extract("example.com:80"), extract("http://example.com/"))
        self.assertNotEqual(extract("https://www.com"), extract("https://com"))
        self.assertNotEqual(extract("https://example.com:8443"), extract("https://example.com"))

    def test_path_and_query(self):
        root = "https://example.com"
        for tail in ["/a/", "//", "/?q=/", "?", "#", "/%2F", "/a//"]:
            with self.subTest(tail=tail):
                self.assertEqual(extract(root + tail)["URLLength"],
                                 len(root + (tail[1:] if tail.startswith("/?") else tail)))
        self.assertEqual(extract(root + "/?a=1&b=2#?")["NoOfQMarkInURL"], 2)

    def test_host(self):
        for host in ["[2001:db8::1]", "192.0.2.1"]:
            row = extract("https://" + host)
            self.assertEqual((row["IsDomainIP"], row["TLDLength"], row["NoOfSubDomain"]), (1, 0, 0))
        self.assertEqual(extract("192.0.2.1.example.org")["IsDomainIP"], 0)
        self.assertEqual(extract("bücher.de"), extract("xn--bcher-kva.de"))
        row = extract("https://www.dkmh.tdmu.edu.vn/")
        self.assertEqual(row["NoOfSubDomain"], 1)
        self.assertEqual(row["TLDLength"], len("edu.vn"))
        self.assertEqual(row["DomainLength"], len("dkmh.tdmu.edu.vn"))

    def test_counts(self):
        url = "https://example.com/Đoạn%20A?x=9&b=%2B#0"
        row = extract(url)
        self.assertEqual(tuple(row), COLUMNS)
        self.assertEqual(len(row), 18)
        self.assertEqual(row["NoOfObfuscatedChar"], 6)
        self.assertEqual(row["ObfuscationRatio"], 6/len(url))
        counts = ["NoOfLettersInURL", "NoOfDegitsInURL", "NoOfEqualsInURL",
                  "NoOfQMarkInURL", "NoOfAmpersandInURL", "NoOfOtherSpecialCharsInURL"]
        self.assertEqual(sum(row[c] for c in counts), len(url))

    def test_training_keeps_row_ids(self):
        urls = pd.Series(["https://example.org/", "", "ftp://example.com",
                          "https://", "https://example.org:99999", "example.org"],
                         index=[12, 30, 4, 5, 9, 20])
        frame, errors = transform(urls)
        self.assertEqual(frame.index.tolist(), [12, 20])
        self.assertEqual([i for i, _ in errors], [30, 4, 5, 9])
        for i in frame.index:
            self.assertEqual(frame.loc[i].to_dict(), extract(urls[i]))
