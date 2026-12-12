"""Task 25. Chọn mẫu lịch sử ngoại tuyến trước khi dự đoán, không mở URL."""
import argparse
import hashlib
import json
from pathlib import Path

import pandas as pd

from .dataset import ROOT, group, sha, source
from backend.app.services.url_features_v3 import extract_url_features_v3

OUT = ROOT / "results/external"
SOURCE_SHA = "21093e2902e5441c86a6daf95e86e7c332046e477fdf109a579d7bd81e586d6c"
DOI = "10.17632/c2gw7fy2j4.3"


def read(path):
    if sha(path) != SOURCE_SHA:
        raise ValueError("Cần dataset_B_05_2020.csv bản gốc Mendeley V3")
    df = pd.read_csv(path, usecols=["url", "status"])
    df["label"] = df.status.map({"legitimate": 1, "phishing": 0})
    if df.label.isna().any():
        raise ValueError("Nhãn không xác định")
    return df


def select(df, blocked, n=700):
    rows = []
    for i, row in df.iterrows():
        try:
            domain = group(row.url)
            extract_url_features_v3(row.url)
        except (ValueError, UnicodeError):
            continue
        if domain in blocked:
            continue
        key = hashlib.sha256(f"external-v1/{i}".encode()).hexdigest()
        rows.append((i, domain, row.label, key))
    pool = pd.DataFrame(rows, columns=["source_index", "domain", "label", "rank"])
    pool = pool[pool.groupby("domain").label.transform("nunique").eq(1)]
    pool = pool.sort_values("rank").drop_duplicates("domain")
    selected = pool.groupby("label").head(n).copy()
    if selected.label.value_counts().to_dict() != {0: n, 1: n}:
        raise ValueError("Không đủ miền độc lập trong mỗi lớp")
    return selected[["source_index", "label"]], pool.label.value_counts().to_dict()


def build(path):
    df = read(path)
    old, _ = source()
    blocked = set(old.URL.map(group))
    blocked.update(pd.read_csv(ROOT / "tests/regression/legitimate_websites.csv").url.map(group))
    selected, available = select(df, blocked)
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = OUT / "manifest.csv"
    selected.to_csv(manifest, index=False)
    meta = dict(doi=DOI, source_sha256=SOURCE_SHA, source_rows=len(df),
                license="CC BY 4.0", historical=True, collection="2020-05",
                eligible_domains=available, per_class=700, stratified_seven_categories=False,
                rows=len(selected), manifest_sha256=sha(manifest), excluded_domain_overlap=0)
    (OUT / "metadata.json").write_text(json.dumps(meta, indent=2)+"\n")


def input_path():
    p = argparse.ArgumentParser()
    p.add_argument("csv", type=Path)
    return p.parse_args().csv


if __name__ == "__main__":
    build(input_path())
