"""So sánh hai mô hình trên đúng một lần thu. Chỉ dùng trong nghiên cứu."""
import argparse
import json

from analysis.v3.dataset import sha
from backend.app.services.collect_v3 import observe_public
from backend.app.services.multisource_v3 import PROFILES
from analysis.v3.baseline32 import predict_row as baseline
from backend.app.services.prediction_v3 import predict_row
from backend.app.services.model_loader import _load_and_validate, V3_DIR, load_v3
from .external import COMMON


def read(directory, role):
    if role not in ('main','page'):
        raise ValueError("Không có ứng viên cho cấu hình này")
    if directory.resolve() == V3_DIR.resolve():
        return load_v3(role)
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
    actual = baseline(row)
    role = actual['configuration']
    result = dict(render=row.quality.get('render'), render_ms=row.quality.get('render_ms', 0),
                  html=row.quality['html_status'], rdap=row.quality['rdap_status'],
                  dns=row.quality['dns_status'], configuration=role,
                  v32={k:actual[k] for k in ('verdict','phishing_probability')})
    current = predict_row(row)
    result['v33'] = current if current['configuration'] else None
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url",help="Chỉ nhập đường dẫn công khai")
    print(json.dumps(compare(observe_public(parser.parse_args().url)),indent=2,ensure_ascii=False,allow_nan=False))
