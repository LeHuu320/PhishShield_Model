from datetime import datetime, timezone
import unittest
from unittest.mock import MagicMock, patch
import dns.resolver
from backend.app.services import collect_v3 as collect
from backend.app.services.feature_pipeline_v3 import from_snapshot

URL = 'https://example.org/'
UTC = datetime(2026, 1, 1, tzinfo=timezone.utc)
PAGE = dict(body='<p>Trang sinh viên</p>', status=200, content_type='text/html', history=[])
DNS = {'A':dict(status='ok',count=1,ttl=120)}


class ObservationTests(unittest.TestCase):
    def test_sparse_html_is_not_missing_or_a_verdict(self):
        for html, flag in [('<main></main><script src="app.js"></script>',True),
                           ('<script></script><form><input type="password"></form>',False),
                           ('<main>Thông báo</main>',False)]:
            row = from_snapshot(URL,UTC,page={**PAGE,'body':html})
            self.assertEqual(row.quality['limited_content'],flag)
            self.assertEqual(row.features['NoOfImage'],0)
        self.assertIsNone(from_snapshot(URL,UTC).features['NoOfImage'])

    def test_recover_transient_dns_only(self):
        with patch.object(dns.resolver,'resolve',side_effect=[TimeoutError(), 'answer']) as fn:
            self.assertEqual(collect.resolve('example.org','A'),'answer')
            self.assertEqual(fn.call_count,2)
        with patch.object(dns.resolver,'resolve',side_effect=dns.resolver.NXDOMAIN) as fn:
            self.assertIsInstance(collect.resolve('example.org','A'),dns.resolver.NXDOMAIN)
            fn.assert_called_once()

    def test_rdap_retry_deadline(self):
        with patch.object(collect,'get',side_effect=[TimeoutError(),{'ok':True}]):
            self.assertTrue(collect.fetch_rdap('example.org',collect.monotonic()+8)['ok'])
        with patch.object(collect,'get',side_effect=TimeoutError()) as get:
            self.assertIsNone(collect.fetch_rdap('example.org',collect.monotonic()))
            get.assert_called_once()

    def test_bad_event_preserves_other_sources(self):
        rdap = dict(objectClassName='domain',ldhName='example.org',events=[
            {'eventAction':'registration','eventDate':None},
            {'eventAction':'registration','eventDate':'2025-01-01T00:00:00Z'}])
        row = collect.combine_sources(URL,UTC,PAGE,rdap,DNS)
        self.assertEqual(row.features['DomainAgeDays'],365)
        self.assertEqual(row.features['NumberOfIPv4'],1)
        self.assertEqual(row.quality['html_status'],'ok')
        bad = collect.combine_sources(URL,UTC,{**PAGE,'final_url':'https://example.net'},rdap,DNS)
        self.assertEqual(bad.features['DomainAgeDays'],365)
        self.assertEqual(bad.quality['html_status'],'not_observed')

    def test_html_budget_and_redirect(self):
        pool = MagicMock()
        client = pool.__enter__.return_value
        first = MagicMock(status=302, headers={'Location':'/home'})
        final = MagicMock(status=200, headers={'Content-Type':'text/html'})
        final.stream.return_value = [b'<p>OK</p>']
        client.urlopen.side_effect = [first, final]
        with patch.object(collect, 'resolve'), patch.object(collect, 'addresses',
                return_value=[collect.ip_address('93.184.216.34')]), \
                patch.object(collect.urllib3, 'HTTPSConnectionPool', return_value=pool), \
                patch.object(collect, 'monotonic', side_effect=[0, .1, 5, 5.5, 6]):
            self.assertEqual(collect.get(URL, 8)['body'], '<p>OK</p>')
        a, b = [call.kwargs['timeout'] for call in client.urlopen.call_args_list]
        self.assertEqual((a.connect_timeout, a.read_timeout), (5, 7))
        self.assertEqual((b.total, b.connect_timeout), (2.5, 2.5))
        first.close.assert_called_once()
        final.close.assert_called_once()

    def test_html_timeout_preserves_network(self):
        rdap = dict(objectClassName='domain',ldhName='example.org',events=[
            {'eventAction':'registration','eventDate':'2020-01-01T00:00:00Z'}])
        with patch.object(collect,'fetch_rdap',return_value=rdap), \
                patch.object(collect,'resolve',return_value=None), \
                patch.object(collect,'get',side_effect=collect.urllib3.exceptions.ReadTimeoutError(
                    None, '/', 'timeout')):
            row = collect.observe_public(URL)
        self.assertEqual(row.quality['html_status'], 'timeout')
        self.assertEqual(row.quality['rdap_status'], 'ok')
        self.assertIsNone(row.features['NoOfImage'])

    def test_compressed_public_html_is_scored(self):
        import gzip
        import zlib
        pool = MagicMock()
        response = pool.__enter__.return_value.urlopen.return_value
        response.status = 200
        body = PAGE["body"].encode()
        with patch.object(collect, "resolve", return_value=None), \
             patch.object(collect, "addresses", return_value=[collect.ip_address("93.184.216.34")]), \
             patch.object(collect, "fetch_rdap", return_value=None), \
             patch.object(collect.urllib3, "HTTPSConnectionPool", return_value=pool):
            for encoding, pack in [("gzip", gzip.compress), ("deflate", zlib.compress)]:
                response.headers = {"Content-Encoding": encoding, "Content-Type": "text/html"}
                data = pack(body)
                response.stream.return_value = [data[:5], data[5:]]
                result = collect.predict_public(URL)
                self.assertEqual(result["collection"]["html"], "ok")
                self.assertEqual(result["configuration"], "page")
                self.assertIsNotNone(result["phishing_probability"])
                response.stream.return_value = [data[:-2]]
                self.assertEqual(collect.predict_public(URL)["collection"]["html"], "invalid_encoding")
                response.stream.return_value = [pack(b"a" * (collect.MAX_HTML + 1))]
                self.assertEqual(collect.predict_public(URL)["collection"]["html"], "too_large")

    def test_unavailable_html_has_specific_reason_and_no_score(self):
        pool = MagicMock()
        response = pool.__enter__.return_value.urlopen.return_value
        response.headers = {"Content-Type": "text/html"}
        with patch.object(collect, "resolve", return_value=None), \
             patch.object(collect, "fetch_rdap", return_value=None), \
             patch.object(collect.urllib3, "HTTPSConnectionPool", return_value=pool):
            self.assertEqual(collect.predict_public(URL)["collection"]["html"], "dns_error")
            self.assertEqual(collect.predict_public("http://example.org")["collection"]["html"], "https_required")
            with patch.object(collect, "addresses", return_value=[collect.ip_address("93.184.216.34")]):
                for status, code in [(403, "http_403"), (429, "http_429"), (200, "challenge")]:
                    response.status = status
                    response.stream.return_value = [b"<title>Just a moment</title>"]
                    result = collect.predict_public(URL)
                    self.assertEqual(result["collection"]["html"], code)
                    self.assertEqual(result["verdict"], "insufficient_data")
                    self.assertIsNone(result["phishing_probability"])

    def test_timeout_recovers_once_with_shared_deadline(self):
        deadline = collect.monotonic()+15
        with patch.object(collect,'get',side_effect=[TimeoutError(), PAGE]) as fetch:
            self.assertEqual(collect.fetch_page(URL,deadline), (PAGE,None,2))
            self.assertEqual([call.args for call in fetch.call_args_list],[(URL,deadline)]*2)
        with patch.object(collect,'get',side_effect=TimeoutError()) as fetch:
            self.assertEqual(collect.fetch_page(URL,collect.monotonic()+.1), (None,"timeout",1))
            fetch.assert_called_once()

    def test_only_retry_transient_errors(self):
        for error, status, count in [
                (ConnectionResetError(), "connection_error", 2),
                (collect.urllib3.exceptions.SSLError("private"), "tls_error", 1),
                (collect.CollectionError("http_403"), "http_403", 1),
                (collect.CollectionError("http_429"), "http_429", 1),
                (collect.CollectionError("blocked_address"), "blocked_address", 1)]:
            with patch.object(collect,'get',side_effect=error) as fetch:
                self.assertEqual(collect.fetch_page(URL,collect.monotonic()+15), (None,status,count))
                self.assertEqual(fetch.call_count,count)

    def test_dns_failures_unscored(self):
        for error, reason in [(dns.resolver.NXDOMAIN(), "dns_not_found"),
                              (dns.exception.Timeout(), "dns_timeout")]:
            with patch.object(collect,"resolve",return_value=error), \
                    patch.object(collect,'fetch_rdap',return_value=None):
                result = collect.predict_public(URL)
            self.assertEqual(result["collection"]["html"],reason)
            self.assertEqual(result["verdict"],"insufficient_data")
            self.assertIsNone(result["phishing_probability"])
