"""Đánh giá cặp mô hình trên quan sát mới có nhãn, không tra cứu Internet."""
import argparse
from pathlib import Path

import pandas as pd
from analysis.v3.dataset import ROOT, group, source, sha
from analysis.v3.multi import write
from analysis.v3.observations import read
from analysis.v3.validate_multi import summarize
from .candidate import compare
from .external import load


def summarize_pairs(pairs):
    report = {}
    if not pairs:
        raise ValueError("Không có mẫu kiểm thử")
    frame = pd.DataFrame(pairs)
    for role, part in [('all',frame), *frame.groupby('role')]:
        result = dict(n=len(part))
        for version in ('v32','v33'):
            available = part.loc[part[version] != 'unavailable']
            result[version] = dict(unscored=len(part)-len(available), scored=len(available),
                                   coverage=len(available)/len(part),
                                   scored_metrics=summarize(available.label,available[version]))
        report[role] = result
    return report


def evaluate(path, external):
    excluded = set(source()[0].URL.map(group)) | set(load(external).domain_id)
    for name in ('legitimate_websites','deep_links'):
        excluded.update(pd.read_csv(ROOT/f'tests/regression/{name}.csv').url.map(group))
    pairs = []
    for domain, label, row in read(path):
        if domain in excluded:
            raise ValueError("Miền trùng dữ liệu phát triển hoặc hồi quy")
        result = compare(row)
        role = result['configuration'] or 'insufficient'
        pairs.append(dict(label=label,role=role,
            v32=result['v32']['verdict'] if result['configuration'] else 'unavailable',
            v33=result['v33']['verdict'] if result['v33'] else 'unavailable'))
    if {x['label'] for x in pairs} != {0,1}:
        raise ValueError("Cần cả hai lớp")
    return dict(sha256=sha(path), results=summarize_pairs(pairs))


if __name__=='__main__':
    cli = argparse.ArgumentParser()
    for key in ['jsonl','external_csv','out']:
        cli.add_argument(key,type=Path)
    args = cli.parse_args()
    if args.out.exists():
        cli.error('Hãy chọn tệp kết quả mới')
    write(args.out,evaluate(args.jsonl,args.external_csv))
