import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import pandas as pd
from fastapi.testclient import TestClient

import run_v3
from analysis.v33.audit import OUT
from analysis.v33.candidate import compare
from backend.app.services import model_loader as loader
from analysis.v33.holdout import regression
from analysis.v33.verify import summarize_pairs
from backend.app.services.feature_pipeline_v3 import from_snapshot


def sample():
    row = json.loads((run_v3.ROOT/'tests/fixtures/pipeline_v3.jsonl').read_text(encoding='utf8').splitlines()[0])
    row.pop('case')
    return row


class CandidateTests(unittest.TestCase):
    def test_replay_frozen(self):
        actual = regression(loader.V3_DIR)
        expected = pd.read_csv(OUT/'replay.csv')
        pd.testing.assert_frame_equal(actual,expected,rtol=1e-5,atol=1e-6)
        self.assertTrue(json.loads((loader.V3_DIR/'registry.json').read_text())['promoted'])

    def test_integrity_before_deserialization(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder/'registry.json').write_bytes((loader.V3_DIR/'registry.json').read_bytes())
            (folder/'main.joblib').write_bytes(b'bad')
            with patch.object(loader, 'V3_DIR', folder), self.assertRaisesRegex(ValueError, 'mã băm'):
                loader.load_v3.__wrapped__('main')

    def test_available_comparisons(self):
        item = sample()
        html = item.pop('page')
        self.assertIsNone(compare(from_snapshot(**item))['v33'])
        del item['records'], item['rdap']
        self.assertIsNone(compare(from_snapshot(**item))['v33'])
        result = compare(from_snapshot(**item,page=html))
        self.assertEqual(result['v33']['feature_count'],9)
        self.assertTrue(result['v33']['explanation'])

    def test_coverage(self):
        pairs = [dict(label=0,role='network',v32='alert',v33='unavailable'),
                 dict(label=1,role='page',v32='review',v33='below')]
        report = summarize_pairs(pairs)['all']['v33']
        self.assertEqual(report['unscored'],1)
        self.assertEqual(report['coverage'],.5)
        self.assertNotIn('accuracy',report['scored_metrics'])

    def test_same_observation_history_and_default(self):
        with TemporaryDirectory() as tmp, patch.dict(os.environ,PHISHSHIELD_DB=tmp+'/test.db'):
            # Dùng riêng FastAPI để không phụ thuộc tệp dist trong kiểm thử Python.
            path = Path(tmp)
            (path/'assets').mkdir()
            (path/'index.html').write_text('app')
            with patch.object(run_v3,'DIST',path):
                application = run_v3.local_app()
                item = sample()
                with patch('app.services.collect_v3.observe_public',return_value=from_snapshot(**item)) as observe:
                    with TestClient(application) as client:
                        body = {'url':item['url']}
                        r = client.post('/api/history/check',json=body).json()
                        observe.assert_called_once()
                        self.assertNotIn('comparison', r)
                        self.assertEqual(r['feature_count'],37)
                        self.assertEqual(r['model_version'],'3.3.0')
                        self.assertEqual(r['app_version'],'3.4.0')
                        saved = client.get('/api/history').json()
                        self.assertEqual(len(saved),1)
                        self.assertEqual(saved[0]['score'],r['phishing_probability'])
                    with TestClient(run_v3.local_app()) as client:
                        default = client.post('/api/v3/predict-url',json=body).json()
                        self.assertNotIn('comparison',default)
                        self.assertEqual(default['app_version'],r['app_version'])
                        self.assertEqual(default['phishing_probability'],r['phishing_probability'])
