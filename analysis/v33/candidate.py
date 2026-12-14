"""So sánh hai mô hình trên đúng một lần thu. Không thay dịch vụ V3.2."""
import argparse
import math
from functools import lru_cache
import json
import pandas as pd

from analysis.v3.dataset import sha
from backend.app.services.collect_v3 import observe_public
from backend.app.services.multisource_v3 import PROFILES
from backend.app.services.prediction_v3 import predict_row, verdict
from backend.app.services.model_loader import _load_and_validate
from backend.app.services.explain_v3 import explain
from backend.app.services.calibration_v3 import calibrated
from .audit import OUT
from .external import COMMON


def read(directory, role):
    if role not in ('main','page'):
        raise ValueError("Không có ứng viên cho cấu hình này")
    registry = json.loads((directory/'candidate.json').read_text(encoding='utf8'))
    file = directory/f'{role}.joblib'
    entry = registry['models'][role]
    columns = COMMON if role=='page' else PROFILES['main']
    if registry['version']!='3.3.0' or sha(file)!=entry['sha256'] or list(columns)!=entry['features']:
        raise ValueError("Sai gói đối chứng V3.3")
    model = _load_and_validate(file,role,columns)
    if (model['configuration']!=role or model['version']!=registry['version']
            or model['threshold']!=entry['threshold'] or model['calibration']!=entry['calibration']
            or not 0<=model['review_threshold']==entry['review']<=model['threshold']):
        raise ValueError("Sai cấu hình V3.3")
    return model


def compare(row):
    actual = predict_row(row)
    role = actual['configuration']
    result = dict(render=row.quality.get('render'), render_ms=row.quality.get('render_ms', 0),
                  html=row.quality['html_status'], rdap=row.quality['rdap_status'],
                  dns=row.quality['dns_status'], configuration=role,
                  v32={k:actual[k] for k in ('verdict','phishing_probability')})
    result['v33'] = preview(row, role)
    return result


@lru_cache(maxsize=2)
def bundled(role):
    return read(OUT/'candidate', role)


def preview(row, role):
    if role not in ('main','page'):
        return None
    bundle = bundled(role)
    cols = bundle['feature_columns']
    frame = pd.DataFrame([row.features],columns=cols,dtype=float)
    raw = float(bundle['pipeline'].predict_proba(frame)[0,0])
    p = float(calibrated(raw,bundle['calibration']))
    if not math.isfinite(p) or not 0 <= p <= 1:
        raise ValueError("Điểm V3.3 không hợp lệ")
    return dict(model_version='3.3.0', configuration=role, feature_count=len(cols),
                phishing_probability=p, threshold=bundle['threshold'],
                verdict=verdict(p,bundle['review_threshold'],bundle['threshold']),
                explanation=explain(bundle,frame,raw)['explanation'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url",help="Chỉ nhập đường dẫn công khai")
    print(json.dumps(compare(observe_public(parser.parse_args().url)),indent=2,ensure_ascii=False,allow_nan=False))
