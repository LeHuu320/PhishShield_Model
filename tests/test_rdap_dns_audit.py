import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import dns.resolver
import pandas as pd

from backend.app.services import phishshield_feature_extractor as backend
from backend.scripts.audit_rdap_dns import audit, schema


class AuditTests(unittest.TestCase):
    def test_schema_and_groups(self):
        names = schema()
        self.assertEqual(names, backend.RDAP_DNS_FEATURE_COLUMNS)
        row = dict.fromkeys(["URL", "Domain", "label", *names], 0)
        row.update(URL="https://example.org", Domain="EXAMPLE.ORG.", DomainAgeDays=None,
                   DomainUpdatedAgeDays=None, DomainExpirationDays=None, AverageTTL=None)
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            path = folder / "input.csv"
            pd.DataFrame([row, row, dict(row, label=1)]).to_csv(path, index=False)
            audit(path, folder)
            result = pd.read_csv(folder / "rdap_dns_checks.csv")
            self.assertEqual(result.rows.tolist(), [3, 1, 2, 1, 1, 1])
            self.assertEqual(json.loads((folder / "rdap_dns_metadata.json").read_text())["domains_both_labels"], 1)
            self.assertEqual(result.host_differs.sum(), 0)
            pd.DataFrame([row, dict(row, label=1, DNSSuccess=1)]).to_csv(path, index=False)
            with self.assertRaisesRegex(ValueError, "vector"):
                audit(path, folder)

    @patch.object(backend.dns.resolver, "Resolver")
    def test_dns_empty_vs_timeout(self, factory):
        resolver = factory.return_value
        for error, success in [(dns.resolver.NoAnswer(), 1), (dns.exception.Timeout(), 0)]:
            resolver.resolve.side_effect = error
            data = backend.query_dns_features("example.org")
            self.assertEqual(data["DNSSuccess"], success)
            self.assertIsNone(data["AverageTTL"])
            self.assertEqual(data["NumberOfIPv4"], 0)

    def test_rdap_flags(self):
        self.assertEqual(backend.extract_rdap_features(None)["RDAPSuccess"], 0)
        self.assertEqual(backend.extract_rdap_features({})["RDAPSuccess"], 1)
        data = backend.extract_rdap_features({"entities": [{"roles": ["Registrar"]}],
                                              "secureDNS": {"delegationSigned": True}})
        self.assertEqual(data["HasRegistrar"], 1)
        self.assertEqual(data["HasDNSSEC"], 1)
        self.assertIsNone(data["DomainAgeDays"])
