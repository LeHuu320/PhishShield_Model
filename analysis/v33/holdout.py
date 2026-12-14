"""74–75. Phát lại HTML ngoại tuyến từ bộ kiểm thử khác, không thực thi trang."""
import argparse
import csv
from pathlib import Path
from urllib.parse import urlsplit
from bs4 import BeautifulSoup
import numpy as np
import pandas as pd
from analysis.v3.dataset import group, source, ROOT
from analysis.v3.multi import write
from backend.app.services.model_loader import load_v3
from backend.app.services.feature_pipeline_v3 import from_snapshot
from backend.app.services.url_features_v3 import extract_url_features_v3
from .train import predict
from .external import load


def archived(mozilla, evaluation):
    for file in sorted(mozilla.glob("*/source.html")):
        if file.stat().st_size > 1_500_000:
            continue
        text = file.read_text(encoding='utf8',errors='replace')
        soup = BeautifulSoup(text,'html.parser')
        tag = soup.find('link',rel='canonical',href=True)
        if tag and urlsplit(tag['href']).scheme in ('http','https'):
            yield tag['href'], text, 1
    with (evaluation/'data_test.csv').open(encoding='utf8') as stream:
        for row in csv.DictReader(stream):
            file = (evaluation/row['scr_path']).with_suffix('.html').resolve()
            if not file.is_relative_to(evaluation.resolve()) or file.stat().st_size > 1_500_000:
                raise ValueError("Tệp ngoài bộ kiểm thử")
            yield "https://"+row['domain']+"/", file.read_text(encoding='utf8',errors='replace'), 0


def collect(mozilla, evaluation, csv_path):
    seen = set(source()[0].URL.map(group)) | set(load(csv_path).domain_id)
    for name in ('legitimate_websites','deep_links'):
        seen.update(pd.read_csv(ROOT/f'tests/regression/{name}.csv').url.map(group))
    rows = []
    for url, html, label in archived(mozilla, evaluation):
        domain = group(url)
        if domain in seen or not extract_url_features_v3(url)['TLDLength']:
            continue
        seen.add(domain)
        # Mốc giờ kỹ thuật, không lấy thông tin mạng. Page không dùng ngày.
        example = from_snapshot(url, '2026-01-01T00:00:00Z', page=dict(
            body=html, status=200, content_type='text/html', history=[]))
        if example.quality['html_status']=='ok':
            rows.append(dict(example.features,label=label))
    return pd.DataFrame(rows)


def report(frame, candidate):
    from .candidate import read
    result = {}
    for tag, bundle in [('v32', load_v3('page')), ('v33',read(candidate,'page'))]:
        scores = predict(bundle, frame)
        warnings = scores >= bundle['threshold']
        result[tag] = {str(label):dict(n=int((frame.label==label).sum()),
                     alerts=int(warnings[frame.label==label].sum())) for label in (0,1)}
    return result


def regression(candidate):
    from .candidate import read
    from backend.app.services.multisource_v3 import NET
    raw = pd.read_csv(ROOT/'results/regression/snapshot_vectors.csv').set_index('case')
    urls = pd.read_csv(ROOT/'tests/regression/legitimate_websites.csv').set_index('case').url
    rows = []
    for case, values in raw.iterrows():
        features = values.to_dict() | extract_url_features_v3(urls[case])
        if not values.DNSSuccess:
            features.update(dict.fromkeys(NET[7:], np.nan))
        if not values.RDAPSuccess:
            features.update(dict.fromkeys(NET[:7], np.nan))
        role = 'main' if pd.notna(features['DomainAgeDays']) else 'page'
        variants = [('snapshot',role,features)]
        if case=='TC004':
            variants.append(('simulated_dns','main',features | dict.fromkeys(NET[7:],0) |
                             dict(NumberOfIPv4=1,AverageTTL=300)))
        for kind, config, row in variants:
            for version, bundle in [('v32',load_v3(config)),('v33',read(candidate,config))]:
                p = float(predict(bundle,pd.DataFrame([row]))[0])
                rows.append(dict(case=case, source=kind, role=config, version=version,
                    p=p, verdict='alert' if p>=bundle['threshold'] else 'review'
                    if p>=bundle['review_threshold'] else 'below'))
    return pd.DataFrame(rows)


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    for key in ['mozilla','evaluation','csv','candidate','out']:
        parser.add_argument(key,type=Path)
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    regression(args.candidate).to_csv(args.out/'replay.csv',index=False)
    write(args.out/'archives.json',report(collect(args.mozilla,args.evaluation,args.csv),args.candidate))
