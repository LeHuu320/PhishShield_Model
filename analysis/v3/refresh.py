"""Huấn luyện URL V3.1 ngoại tuyến, không truy cập địa chỉ trong dữ liệu."""
import argparse
import hashlib
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from backend.app.services.calibration_v3 import logits, calibrated
from backend.app.services.profile_v3 import FIELDS, VERSION, DIGEST, extract
from . import external, splits
from .dataset import ROOT, group, sha, source, deduplicate
from .train import candidates, metrics
from .calibrate import choose

WANGCHUK = 'fccce1a99282b3cd8a1fe08fa83350fe44f7afc4c8889a6d0a94ef9c4d7897e3'
MIX = "accb2dfbfd3329a8b5cb1b85dcad90314a660c272be755cb45d0f6865014b466"
COLS = list(FIELDS)


def partition(domain):
    bucket = int(hashlib.sha256(('v31/' + domain).encode()).hexdigest(), 16) % 100
    return ('train' if bucket < 70 else 'tune' if bucket < 80 else 'calibrate'
            if bucket < 85 else 'threshold' if bucket < 90 else 'test')


def valid_group(url):
    try:
        return group(url)
    except (ValueError, UnicodeError):
        return None


def build(wang, mix, outside, only=None):
    if sha(wang) != WANGCHUK:
        raise ValueError("Sai dataset2.csv")
    w = pd.read_csv(wang)
    w["label"] = 1 - w.pop("Label")
    if sha(mix) != MIX:
        raise ValueError("Sai URL dataset.csv")
    m = pd.read_csv(mix).rename(columns={"url": "URL"})
    m["label"] = m.pop("type").map({"legitimate": 1, "phishing": 0})
    m["domain"] = m.URL.map(valid_group)
    original, _ = source()
    manifest = splits.load()
    phi = original.loc[manifest.index].copy()
    phi["domain"] = phi.URL.map(group)
    assigned = dict(zip(phi.domain, manifest.split))
    w["domain"] = w.URL.map(valid_group)
    blocked = set(external.read(outside).url.map(valid_group))
    blocked.update(pd.read_csv(ROOT / "tests/regression/legitimate_websites.csv").url.map(group))
    data, conflicts = deduplicate(pd.concat([phi.assign(origin="phi"), w.assign(origin="wang"),
                                            m.assign(origin="mix")],
                                            ignore_index=True))
    data = data[data.domain.notna() & ~data.domain.isin(blocked)].copy()
    data["split"] = data.domain.map(lambda d: assigned.get(d) or partition(d))
    if data.groupby("domain").split.nunique().max() != 1:
        raise ValueError("Trùng miền")
    # Giới hạn cả kích thước kiểm thử để một miền không chi phối kết quả.
    data = data.sample(frac=1, random_state=42).groupby(["domain", "label"]).head(25)
    if only is not None:
        data = data[data.split == only]

    def safe(url):
        try:
            return extract(url)
        except (ValueError, UnicodeError):
            return {}
    print("rows", len(data), flush=True)
    x = pd.DataFrame.from_records((safe(u) for u in data.URL), columns=COLS)
    x.index = data.index
    print("conflicts", conflicts, "invalid", x.isna().any(axis=1).sum(), flush=True)
    return data.join(x).dropna().drop(columns="URL")


def review_cutoff(labels, prob, threshold):
    """Mốc kiểm tra thêm từ phân vị 5% của lớp phishing trên tập chọn ngưỡng."""
    return min(threshold, float(np.quantile(prob[np.asarray(labels) == 0], .05, method="lower")))


def fit(data, out):
    fit, tune, cal, selection, test = [data[data.split == part] for part in splits.PARTS]
    scores = {}
    best = None
    # Giới hạn ảnh hưởng của các miền có rất nhiều mẫu cùng nhãn.
    weights = (20 / fit.groupby(["domain", "label"]).label.transform("size")).clip(upper=1)
    for name, model in candidates():
        pipe = Pipeline([("imputer", SimpleImputer(strategy="median", keep_empty_features=True)
                          .set_output(transform="pandas")), ("model", model)])
        pipe.fit(fit[COLS], fit.label, model__sample_weight=weights)
        p = pipe.predict_proba(tune[COLS])[:, 0].astype(float)
        limit = choose(tune.label, p, .015)
        score = metrics(tune.label, p, limit)
        scores[name] = score
        print(name, score['f1'], score['fpr'], flush=True)
        # Chỉ hai họ có TreeSHAP gốc được đóng gói.
        if not name.startswith("RF") and (best is None or score['f1'] > scores[best]['f1']):
            best, winner = name, pipe
    winner["model"].set_params(n_jobs=1)
    def raw(df):
        return winner.predict_proba(df[COLS])[:, 0].astype(float)
    reg = LogisticRegression().fit(logits(raw(cal))[:, None], cal.label.eq(0))
    params = dict(slope=float(reg.coef_[0, 0]), intercept=float(reg.intercept_[0]))
    prob = calibrated(raw(selection), params)
    threshold = choose(selection.label, prob, .015)
    bundle = dict(pipeline=winner, model_name=type(winner["model"]).__name__, configuration="url",
                  threshold=threshold, review_threshold=review_cutoff(selection.label, prob, threshold),
                  calibration=params, feature_columns=COLS,
                  schema_sha256=DIGEST, version=VERSION, research_only=True,
                  label_mapping={0: "Phishing", 1: "Legitimate"})
    out.mkdir(parents=True, exist_ok=True)
    path = out / "url.joblib"
    joblib.dump(bundle, path, compress=3)
    registry = dict(version=VERSION, schema_sha256=DIGEST, research_only=True,
                    available={"url": sha(path)}, unavailable={"network": "missing_verified_network",
                    "main": "missing_verified_html_and_network"})
    (out / "registry.json").write_text(json.dumps(registry, indent=2) + "\n")
    report = dict(review_threshold=bundle["review_threshold"], selected=best, tune=scores, calibration=params,
                  selection=metrics(selection.label, prob, threshold), sha256=sha(path),
                  test={name: metrics(df.label, calibrated(raw(df), params), threshold)
                        for name, df in [('combined', test), *test.groupby('origin')]})
    data.groupby(['origin','split','label']).agg(rows=('domain','size'), domains=('domain','nunique'),
        paths=('PathDepth', lambda x: int((x>0).sum()))).to_csv(out/'counts.csv')
    (out/'training.json').write_text(json.dumps(report, indent=2) + '\n')


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for arg in ("wang", "mix", "external", "output"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    fit(build(args.wang, args.mix, args.external), args.output)
