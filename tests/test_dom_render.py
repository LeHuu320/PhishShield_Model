import os
import subprocess
import unittest
from time import monotonic
from unittest.mock import MagicMock, patch

from backend.app.services import collect_v3 as collect, dom_render
from backend.app.services.feature_pipeline_v3 import from_snapshot

URL = "https://portal.example.org/#/home"
UTC = "2026-01-01T00:00:00Z"
SHELL = '<main id="root"></main><script src="/app.js"></script>'
DNS = {"A":{"status":"ok","count":1,"ttl":60}}


def page(body):
    return dict(body=body,status=200,content_type="text/html",history=[],final_url=URL)


def enrich(body):
    p = page(body) if body else None
    row = from_snapshot(URL,UTC,page=p,records=DNS)
    return collect.enrich(row,URL,UTC,p,None,DNS)


class RenderingTests(unittest.TestCase):
    def test_skip_normal_missing_and_sensitive_controls(self):
        with patch.object(dom_render,'render') as render:
            for html in ('<p>Tin tức</p>', '<form><input type="password"></form>'+SHELL,
                         '<button>Gửi</button>'+SHELL, '<img src="logo.png">'+SHELL):
                self.assertEqual(enrich(html).quality['render'],'not_needed')
            self.assertEqual(enrich(None).quality['render'],'no_html')
            render.assert_not_called()

    def test_keep_initial_data_on_failure(self):
        for status in ('busy','unavailable','timeout','failed','unchanged','oversize'):
            with patch.object(dom_render,'render',return_value=dict(status=status)):
                row = enrich(SHELL)
                self.assertEqual(row.quality['render'],status)
                self.assertTrue(row.quality['limited_content'])
                self.assertEqual(row.features['NoOfJS'],1)
                self.assertEqual(row.features['NumberOfIPv4'],1)
        with patch.object(dom_render,'render',return_value=dict(status='rendered',body=SHELL)):
            self.assertEqual(enrich(SHELL).quality['render'],'unchanged')

    def test_no_redirect_or_html_for_script(self):
        pool = MagicMock()
        response = pool.__enter__.return_value.urlopen.return_value
        response.headers = {"Content-Type":"text/html","Location":"/redirect.js"}
        with patch.object(collect, 'resolve'), patch.object(collect, 'addresses',
                return_value=[collect.ip_address('93.184.216.34')]), \
                patch.object(collect.urllib3,'HTTPSConnectionPool',return_value=pool):
            for status in (302,200):
                response.status = status
                self.assertIsNone(collect.get(URL,monotonic()+3,script=True))
            response.stream.assert_not_called()

    def test_only_predeclared_same_origin_scripts(self):
        fetch = MagicMock(return_value="window.loaded=true")
        html = SHELL*2 + ''.join(f'<script src="{src}"></script>' for src in (
            '//example.org/file.js','https://portal.example.org:8000/app.js','/x.json',
            'http://portal.example.org/app.js','https://user@portal.example.org/app.js'))
        with patch.object(dom_render,'run_worker',return_value={'status':'unchanged'}) as worker:
            dom_render.render(page(html),fetch)
            fetch.assert_called_once()
            self.assertEqual(list(worker.call_args.args[0]['scripts']),['https://portal.example.org/app.js'])
            self.assertEqual(worker.call_args.args[0]['url'],URL)

    def test_worker_timeout_and_slot_limit(self):
        with patch.object(dom_render.subprocess,'run',side_effect=subprocess.TimeoutExpired('worker',11)):
            self.assertEqual(dom_render.run_worker({})['status'],'timeout')
        with patch.object(dom_render.SLOTS,'acquire',return_value=False):
            self.assertEqual(enrich(SHELL).quality['render'],'busy')

    def test_same_row_for_both_models(self):
        with patch.object(collect,'resolve',return_value=None), \
                patch.object(collect,'fetch_rdap',return_value=None), \
                patch.object(collect,'get',return_value=page(SHELL)) as fetch, \
                patch.object(dom_render,'render',return_value=dict(status='rendered',
                    body='<title>Portal</title><img src="logo.png">'+SHELL)) as render, \
                patch.object(collect,'predict_row',return_value={'configuration':'page'}) as main:
            compare = MagicMock(return_value={})
            result = collect.predict_public(URL,compare=compare)
            fetch.assert_called_once()
            render.assert_called_once()
            self.assertIs(main.call_args.args[0],compare.call_args.args[0])
            self.assertEqual(main.call_args.args[0].features['NoOfImage'],1)
            self.assertEqual(result['collection']['render'],'rendered')
            self.assertFalse(result['collection']['limited_content'])
            self.assertNotIn('body',result['collection'])

    @unittest.skipUnless(os.getenv('PHISHSHIELD_TEST_BROWSER')=='1','Cần Chromium cục bộ')
    def test_isolated_browser_delayed_dom(self):
        js = """setTimeout(async () => {
            let blocked = false;
            try { await fetch('/private'); } catch { blocked = true; }
            if (blocked && !document.cookie && location.hash === '#/home') {
              document.title='Portal';
              document.querySelector('main').innerHTML='<img alt="Logo"><button>OK</button>';
            }
        }, 5100)"""
        with patch.object(collect,'get',return_value=js):
            row = enrich(SHELL)
        self.assertEqual(row.quality['render'],'rendered')
        self.assertEqual(row.features['HasTitle'],1)
        self.assertEqual(row.features['NoOfImage'],1)
        self.assertEqual(row.features['NumberOfIPv4'],1)
        self.assertGreaterEqual(row.quality['render_ms'],5100)
