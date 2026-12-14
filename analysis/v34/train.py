"""Huấn luyện và kiểm toán V3.4 trên dữ liệu đóng băng, không mở URL."""
import argparse
import hashlib
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from analysis.v3.dataset import sha
from analysis.v3.multi import models, write
from analysis.v33.audit import data
from analysis.v33.external import load, SOURCE_SHA
from analysis.v33.train import fit_model, evaluate, predict, sparse, SPARSE
from backend.app.services.model_loader import load_v3
from backend.app.services.schema_v34 import VERSION, PROFILES
from backend.app.services.multisource_v3 import NET


def development(domain):
    value = int(hashlib.sha256(("v34/" + domain).encode()).hexdigest(), 16) % 10
    return ("train", "tune", "calibrate", "threshold")[max(0, value - 6)]


def augment(frame, pilot=False):
    train = frame[(frame.split == "train") & frame.NoOfJS.gt(0)]
    extra = train.sample(frac=.2, random_state=34).copy()
    fields = [c for c in SPARSE if c in extra]
    extra[fields] = np.nan
    if "DomainAgeDays" in extra:
        extra.loc[extra.index[::2], list(NET[:7])] = np.nan
    if not pilot and "DomainAgeDays" in extra:
        extra = pd.concat([extra, sparse(train.sample(frac=.20, random_state=42))])
    return pd.concat([frame, extra], ignore_index=True), len(extra)


def audit(bundle, test, tag):
    cols = bundle["feature_columns"]
    x = test[cols].sample(n=min(len(test), 2000), random_state=34)
    pipe = bundle["pipeline"]
    phi = pipe["model"].booster_.predict(pipe["imputer"].transform(x), pred_contrib=True, num_threads=2)
    share = np.abs(phi[:, :-1]).mean(axis=0)
    p = predict(bundle, x)
    for name, weight in zip(cols, share / share.sum()):
        copy = x.copy()
        copy[name] = np.random.default_rng(34).permutation(copy[name])
        q = predict(bundle, copy)
        yield dict(model=tag, feature=name, share=weight, mean_abs_shift=np.abs(p-q).mean(),
                   changed=int(((p >= bundle["threshold"]) != (q >= bundle["threshold"])).sum()))


def run(df, ext, out, pilot=False):
    out.mkdir(exist_ok=True, parents=True)
    eligible = df[df.eligible]
    test = eligible[eligible.split == "test"]
    outside = ext[ext.split != "train"]
    shared = ext[ext.split == "test"]
    dev = ext[ext.split == "train"].copy()
    dev["split"] = dev.domain_id.map(development)
    if set(dev.domain_id) & set(outside.domain_id):
        raise ValueError("Trùng miền ngoài")
    dev["domain_id"] = "external/" + dev.domain_id
    # Hiệu chỉnh Page trên miền bổ sung, không sử dụng miền kiểm thử.
    if not pilot:
        page_source = df[~df.split.isin(["calibrate", "threshold"])]
    else:
        page_source = df
    meta = ["domain_id", "label", "split"]
    page = pd.concat([page_source[list(PROFILES["page"]) + meta], dev], ignore_index=True)
    main, n_main = augment(eligible, pilot)
    page, n_page = augment(page, pilot)
    results, importance, registry, tuning = [], [], {}, []

    def report(name, bundle, sample, cohort):
        results.append(dict(model=name, cohort=cohort, **evaluate(bundle, sample)))

    def fit(frame, fields):
        return fit_model(frame, fields, dict(models())["LGB"])

    for role, frame in [("main", main), ("network", eligible), ("page", page), ("url", df)]:
        bundle, scores = fit(frame, PROFILES[role])
        tuning.append(dict(role=role, **scores))
        bundle.update(configuration=role, version=VERSION)
        file = out / (role + ".joblib")
        joblib.dump(bundle, file, compress=3)
        registry[role] = dict(sha256=sha(file), features=bundle["feature_columns"],
            threshold=bundle["threshold"], review=bundle["review_threshold"], calibration=bundle["calibration"])
        tag = "v34_" + role
        print(tag, scores, flush=True)
        report(tag, bundle, test, "historical_main")
        if role in ("page", "url"):
            report(tag, bundle, outside, "external_v34")
            report(tag, bundle, shared, "external_paired")
            report(tag, bundle, df[(df.split=="test") & ~df.eligible], "historical_no_network")
        if role == "page":
            for sample, cohort in [(shared, "external_paired"), (test, "historical_main"),
                                   (df[(df.split=="test") & ~df.eligible], "historical_no_network")]:
                report("v33_page", load_v3("page"), sample, cohort)
        if role == "main":
            reference = load_v3("main")
            report("v33_main", reference, test, "historical_main")
            for name, model in [("v33_main", reference), (tag, bundle)]:
                importance.extend(audit(model, test, name))
                report(name, model, sparse(test), "stress_zero")
        if role == "network":
            report(tag, bundle, sparse(test), "stress_routed")
    for name, omit in [("image", ["NoOfImage"]), ("title", ["HasTitle"]), ("sparse", SPARSE),
                       ("network", NET)]:
        bundle, _ = fit(main, [k for k in PROFILES["main"] if k not in omit])
        report("minus_" + name, bundle, test, "historical_main")
        report("minus_" + name, bundle, sparse(test), "stress_zero")
    write(out/"registry.json", dict(version=VERSION, promoted=False, models=registry,
          external_sha256=SOURCE_SHA, synthetic_main=n_main, synthetic_page=n_page,
          external_train=int(dev.split.eq("train").sum()), external_train_scripts=int(
          (dev.split.eq("train") & dev.NoOfJS.gt(0)).sum())))
    pd.DataFrame(importance).to_csv(out/"importance.csv", index=False)
    pd.DataFrame(results).to_csv(out/"metrics.csv", index=False)
    pd.DataFrame(tuning).to_csv(out/"tune.csv", index=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("external", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--pilot", action="store_true")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Chọn thư mục mới")
    run(data(), load(args.external), args.output, args.pilot)
