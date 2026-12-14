"""Thí nghiệm có kiểm soát trên dữ liệu lịch sử. Không mở URL mẫu."""
import argparse
import json
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.ensemble import RandomForestClassifier
from lightgbm import LGBMClassifier
from xgboost import XGBClassifier, DMatrix
from backend.app.services.multisource_v3 import (
    URL, HOST, PAGE, NET, FULL)
from .baseline32 import PROFILES, VERSION, DIGEST
from backend.app.services.calibration_v3 import calibrated, logits
from .dataset import ROOT, source, group, sha
from .splits import load, PARTS
from .train import metrics
from .calibrate import choose, reliability


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf8")


def historical(out, include_unavailable=False):
    original, digest = source()
    split = load()
    if split.groupby("domain_id").split.nunique().max() != 1:
        raise ValueError("Trùng miền")
    df = pd.read_csv(ROOT / "PhiUSIIL_Extended_WHOIS_DNS.csv", usecols=list(FULL) + ["label"])
    cols = list(FULL)
    audit = df[cols].agg(["count", "nunique", "min", "max"]).T
    audit["missing"] = df[cols].isna().sum()
    audit["main"] = audit.index.isin(PROFILES["main"])
    audit["network"] = audit.index.isin(PROFILES["network"])
    audit.to_csv(out / "audit66.csv", index_label="feature")
    df = df.loc[split.index].copy()
    if not df.label.equals(split.label):
        raise ValueError("Sai nhãn")
    # Thay 18 cột URL bằng các giá trị tính lại từ URL gốc theo V3.
    df[list(split.columns.intersection(URL))] = split[list(split.columns.intersection(URL))]
    df["split"] = split.split
    df["domain_id"] = split.domain_id
    # Loại toàn bộ miền của các ca minh họa khỏi mọi giai đoạn.
    cases = pd.read_csv(ROOT / "tests/regression/legitimate_websites.csv")
    hosts = original.URL.loc[df.index].map(group)
    if df.split.groupby(hosts).nunique().max() != 1:
        raise ValueError("Trùng miền đăng ký")
    df = df.loc[~hosts.isin(set(cases.url.map(group)))].copy()
    df.loc[df.RDAPSuccess != 1, list(NET[:7])] = np.nan
    df.loc[df.DNSSuccess != 1, list(NET[7:])] = np.nan
    df.loc[df.DomainUpdatedAgeDays < 0, "DomainUpdatedAgeDays"] = np.nan
    df["eligible"] = df.DomainAgeDays.notna() | df.NumberOfIPv4.gt(0) | df.NumberOfIPv6.gt(0)
    df.groupby(["split","eligible","label"]).agg(rows=("label","size"), domains=("domain_id","nunique")).to_csv(out/"coverage.csv")
    write(out/"source.json", dict(source_sha256_crlf=digest, original=len(original), unique=len(split),
          excluded_domains_rows=len(split)-len(df), eligible=int(df.eligible.sum()), overlap_domains=0,
          schema_sha256=DIGEST, profiles=PROFILES, historical=True))
    return df if include_unavailable else df.loc[df.eligible].copy()


def models():
    common = dict(n_jobs=3, random_state=42)
    yield "RF", RandomForestClassifier(n_estimators=90, max_depth=14, min_samples_leaf=3, **common)
    yield "XGB", XGBClassifier(n_estimators=180, max_depth=5, learning_rate=.08,
          colsample_bytree=.75, subsample=.85, tree_method="hist", **common)
    yield "LGB", LGBMClassifier(n_estimators=180, num_leaves=23, learning_rate=.07,
          colsample_bytree=.75, deterministic=True, force_col_wise=True, verbosity=-1, **common)


def run(out, observations=None):
    out.mkdir(parents=True, exist_ok=True)
    if observations is None:
        data = historical(out)
    else:
        from .observations import build
        data = build(observations, out)
    fit, tune, cal, select, test = [data[data.split == key] for key in PARTS]
    weights = (10 / fit.groupby(["domain_id", "label"]).label.transform("size")).clip(upper=1)
    variants = {"full66": FULL, "minus_external": tuple(k for k in FULL if k != "NoOfExternalRef"),
                "host": HOST, "page": PROFILES["page"], "without_url": PAGE + NET,
                "network": PROFILES["network"], "main": PROFILES["main"]}
    results, comparisons, importance = {}, [], []
    for role, names in variants.items():
        cols = list(names)
        best = None
        for name, estimator in models():
            if role not in ("main", "network") and name != "XGB":
                continue
            pipe = Pipeline([("imputer", SimpleImputer(strategy="median", keep_empty_features=True)
                             .set_output(transform="pandas")), ("model", estimator)])
            pipe.fit(fit[cols], fit.label, model__sample_weight=weights)
            prob = pipe.predict_proba(tune[cols])[:, 0]
            score = metrics(tune.label, prob, choose(tune.label, prob, .02))
            comparisons.append(dict(role=role, model=name, columns=len(names), **score))
            print(role, name, score["f1"], flush=True)
            # Phục vụ cần TreeSHAP log-odds gốc, RF chỉ làm đối chứng.
            if name != "RF" and (best is None or score["f1"] > best):
                best, winner = score["f1"], pipe
        model = winner["model"]
        model.set_params(n_jobs=1)
        def raw(part):
            return winner.predict_proba(part[cols])[:, 0].astype(float)
        reg = LogisticRegression().fit(logits(raw(cal))[:,None], cal.label.eq(0))
        params = dict(slope=float(reg.coef_[0,0]), intercept=float(reg.intercept_[0]))
        if params["slope"] <= 0:
            raise ValueError("Hiệu chỉnh không đồng biến")
        p = calibrated(raw(select), params)
        threshold = choose(select.label, p, .02)
        review = min(threshold, float(np.quantile(p[select.label.eq(0)], .05, method="lower")))
        bundle = dict(pipeline=winner, model_name=type(model).__name__, configuration=role,
            threshold=threshold, review_threshold=review, calibration=params, feature_columns=cols,
            schema_sha256=DIGEST, version=VERSION, research_only=True,
            label_mapping={0: "Phishing", 1: "Legitimate"})
        if role in ("main","network","page"):
            joblib.dump(bundle, out / f"{role}.joblib", compress=3)
        pt = calibrated(raw(test), params)
        results[role] = dict(model=bundle["model_name"], columns=len(cols), calibration=params,
            review_threshold=review, selection=metrics(select.label,p,threshold),
            test=metrics(test.label,pt,threshold), reliability=reliability(test.label,pt),
            review=int(((pt>=review)&(pt<threshold)).sum()))
        x = winner["imputer"].transform(test[cols].sample(min(len(test), 2000), random_state=42))
        phi = (model.get_booster().predict(DMatrix(x), pred_contribs=True) if hasattr(model, "get_booster")
               else model.booster_.predict(x, pred_contrib=True, num_threads=1))
        means = np.abs(phi[:,:-1]).mean(axis=0)
        for key, mean in zip(cols, means):
            importance.append(dict(role=role, feature=key, mean_abs_shap=mean, share=mean/means.sum()))
    pd.DataFrame(comparisons).to_csv(out/"tune.csv", index=False)
    pd.DataFrame(importance).sort_values(["role","share"], ascending=[True,False]).to_csv(out/"importance.csv",index=False)
    write(out/"metrics.json", results)
    registry = dict(version=VERSION, schema_sha256=DIGEST, research_only=True,
        available={k:sha(out/f"{k}.joblib") for k in ["main","network","page"]})
    write(out/"multi.json", registry)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--observations", type=Path)
    args = parser.parse_args()
    run(args.output, args.observations)
