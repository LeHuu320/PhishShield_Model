import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch

import dns.exception
import dns.resolver

from analysis.rdap_dns_v3 import FIXTURES, OUT, export
from backend.app.services.rdap_dns_v3 import (
    COLUMNS, CANDIDATES, RECORDS, extract_rdap_dns_v3, from_responses, identities,
)

UTC = "2026-01-01T00:00:00Z"
URL = "https://www.example.org/"


def observe(**kwargs):
    return extract_rdap_dns_v3(URL, UTC, **kwargs)


def domain(**kwargs):
    return dict(objectClassName="domain", ldhName="example.org", **kwargs)


class NetworkV3Tests(unittest.TestCase):
    def test_domains(self):
        for host, expected in [("WWW.Example.ORG.", "example.org"),
                               ("a.b.example.co.uk", "example.co.uk"),
                               ("m.example.com.au", "example.com.au"),
                               ("dkmh.tdmu.edu.vn", "tdmu.edu.vn"),
                               ("user.github.io", "github.io"),
                               ("bücher.de", "xn--bcher-kva.de"), ("co.uk", None)]:
            self.assertEqual(identities(host)[1], expected)
        self.assertEqual(identities(URL)[0], "www.example.org")

    def test_ip(self):
        for ip in ["192.0.2.1", "[2001:db8::1]"]:
            obs = extract_rdap_dns_v3(ip, UTC, domain(), {"A": {"status": "no_data"}})
            self.assertEqual(obs.rdap_status, "not_applicable")
            self.assertEqual(set(obs.dns_status.values()), {"not_applicable"})
            self.assertTrue(all(obs.features[c] is None for c in CANDIDATES))

    def test_time(self):
        events = [{"eventAction": action, "eventDate": date} for action, date in [
            ("registration", "2025-12-30T00:00:00Z"), ("registration", "2025-01-01T07:00:00+07:00"),
            ("last changed", "2025-12-27T00:00:00Z"), ("last changed", "2025-12-31T00:00:00Z"),
            ("last changed", "2027-01-01T00:00:00Z"), ("last update of RDAP database", UTC),
            ("expiry", "2025-12-31T00:00:00Z"), ("expiry", "invalid")]]
        f = observe(rdap=domain(events=events)).features
        self.assertEqual(tuple(f.values())[:3], (365, 1, -1))
        self.assertEqual(f, observe(rdap=domain(events=events[::-1])).features)
        with self.assertRaises(ValueError):
            extract_rdap_dns_v3(URL, "2026-01-01")

    def test_no_fallback_to_database_update(self):
        events = [{"eventAction": "last update of RDAP database", "eventDate": UTC},
                  {"eventAction": "registration", "eventDate": "2027-01-01T00:00:00Z"}]
        f = observe(rdap=domain(events=events)).features
        self.assertIsNone(f["DomainAgeDays"])
        self.assertIsNone(f["DomainUpdatedAgeDays"])

    def test_missing_and_empty(self):
        f = observe(rdap=domain()).features
        for key in ["HasRegistrar", "HasDNSSEC", "RDAPNameServerCount", "DomainStatusCount"]:
            self.assertIsNone(f[key])
        f = observe(rdap=domain(entities=[], secureDNS={"delegationSigned": False},
                                nameservers=[], status=[])).features
        self.assertEqual(tuple(f.values())[3:8], (0, 0, 0, 0, 1))
        self.assertEqual(observe(rdap={}).rdap_status, "invalid")
        self.assertEqual(observe(rdap=dict(domain(), ldhName="example.com")).rdap_status, "domain_mismatch")

    def test_dedup(self):
        f = observe(rdap=domain(nameservers=[None, {"ldhName": "NS.example.org."},
                                            {"ldhName": "ns.example.org"}],
                                status=["Active", "active", None], entities=[{"roles": ["Registrar"]}],
                                secureDNS={"delegationSigned": True})).features
        self.assertEqual(tuple(f.values())[3:8], (1, 1, 1, 1, 1))

    def test_backend_and_snapshot(self):
        data = json.loads(FIXTURES.read_text().splitlines()[1])
        data.pop("case")
        a = MagicMock()
        a.__len__.return_value = 1
        a.rrset.ttl = 60
        replies = dict(A=a, AAAA=dns.resolver.NoAnswer(), NS=dns.resolver.NoNameservers(),
                       MX=dns.exception.Timeout(), TXT=dns.resolver.NoAnswer())
        obs = from_responses(data["url"], UTC, data["rdap"], replies)
        self.assertEqual(obs, extract_rdap_dns_v3(**data))
        self.assertIsNone(obs.features["HasMXRecord"])
        self.assertEqual(obs.features["HasTXTRecord"], 0)
        self.assertEqual(obs.features["DNSSuccess"], 1)

    def test_all_failed(self):
        obs = from_responses(URL, UTC, None, {"A": dns.resolver.NXDOMAIN(), "MX": TimeoutError()})
        self.assertEqual(obs.dns_status["A"], "nxdomain")
        self.assertEqual(obs.dns_status["MX"], "timeout")
        self.assertEqual(obs.features["DNSSuccess"], 0)
        self.assertIsNone(obs.features["AverageTTL"])
        self.assertIsNone(obs.features["NumberOfIPv4"])
        self.assertIsNone(obs.features["MXRecordCount"])

    def test_no_data(self):
        obs = observe(records={k: {"status": "no_data"} for k in RECORDS})
        self.assertEqual(obs.features["DNSSuccess"], 1)
        self.assertIsNone(obs.features["AverageTTL"])
        for key, _ in RECORDS.values():
            self.assertEqual(obs.features[key], 0)

    def test_malformed(self):
        obs = observe(records={"MX": {"status": "ok", "count": -1},
                               "A": {"status": "no_data", "count": 1}})
        self.assertEqual(obs.dns_status["A"], "invalid")
        self.assertIsNone(obs.features["HasMXRecord"])
        with self.assertRaises(ValueError):
            observe(records={"Unknown": {}})

    def test_ttl_per_rrset(self):
        obs = observe(records={"A": {"status": "ok", "count": 4, "ttl": 0},
                               "MX": {"status": "ok", "count": 1, "ttl": 100}})
        self.assertEqual(obs.features["AverageTTL"], 50)
        self.assertEqual(len(CANDIDATES), 14)
        self.assertEqual(tuple(obs.features), COLUMNS)

    def test_export(self):
        with tempfile.TemporaryDirectory() as tmp, patch("socket.getaddrinfo", side_effect=AssertionError):
            export(FIXTURES, Path(tmp))
            for name in ["observations.csv", "candidates.csv"]:
                self.assertEqual((Path(tmp) / name).read_text(), (OUT / name).read_text())
