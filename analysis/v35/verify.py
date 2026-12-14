"""Đánh giá ba phiên bản trên cùng quan sát JSONL có nhãn, không mở liên kết."""
import argparse
from collections import Counter
from pathlib import Path

import pandas as pd

from analysis.v3.dataset import ROOT, group, sha, source
from analysis.v3.multi import write
from analysis.v3.observations import read
from analysis.v33.external import load
from backend.app.services.prediction_v3 import predict_row
from diagnose_v3 import coverage


def summarize(items):
    labels = Counter(label for label, _ in items)
    results = [r for _, r in items]
    actions = Counter((label, r["verdict"]) for label, r in items)
    definitive = actions[0,"alert"] + actions[1,"below"]
    total = sum(labels.values())
    decided = coverage(results)["decisions"]
    return dict(**coverage(results), decision_accuracy=definitive/decided if decided else None,
        review_rate=(actions[0,"review"]+actions[1,"review"])/total if total else None, roles=dict(Counter(
        r.get("configuration") or "none" for r in results)),
        alerts_on_legitimate=actions[1, "alert"], detected=actions[0, "alert"],
        false_positives_rate=actions[1, "alert"]/labels[1] if labels[1] else None,
        detection_rate=actions[0, "alert"]/labels[0] if labels[0] else None,
        reviews=actions[1, "review"] + actions[0, "review"],
        missed_below=actions[0, "below"], explained=sum(bool(r.get("explanation")) for r in results))


def evaluate(path, external):
    excluded = set(source()[0].URL.map(group)) | set(load(external).domain_id)
    for file in ("legitimate_websites", "deep_links"):
        excluded.update(pd.read_csv(ROOT/f"tests/regression/{file}.csv").url.map(group))
    pairs = {"v33": [], "v34": [], "v35": []}
    counts = Counter()
    for domain, label, row in read(path):
        if domain in excluded:
            raise ValueError("Miền đã xuất hiện trong dữ liệu nghiên cứu")
        counts[label] += 1
        for key in pairs:
            pairs[key].append((label, predict_row(row, v34=key=="v34", v35=key=="v35")))
    if not counts[0] or not counts[1]:
        raise ValueError("Cần đủ hai lớp")
    return dict(source_sha256=sha(path), legitimate=counts[1], phishing=counts[0],
                enough_samples=min(counts.values()) >= 500,
                **{key: summarize(values) for key, values in pairs.items()})


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    for key in ("jsonl", "external_csv", "out"):
        cli.add_argument(key, type=Path)
    args = cli.parse_args()
    if args.out.exists():
        cli.error("Chọn tệp kết quả mới")
    write(args.out, evaluate(args.jsonl, args.external_csv))
