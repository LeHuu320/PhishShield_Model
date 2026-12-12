"""So sánh hai phiên bản đã cố định trên các miền tách biệt. Chỉ đọc CSV."""
import json
from urllib.parse import urlsplit

import joblib
import pandas as pd
import numpy as np
import xgboost as xgb
from backend.app.services.prediction_v3 import verdict

from backend.app.services.calibration_v3 import calibrated
from backend.app.services.model_loader import load_v3, V3_DIR
from backend.app.services.profile_v3 import extract
from backend.app.services.url_features_v3 import extract_url_features_v3
from . import external
from .dataset import ROOT, OUT, group, source, sha
from .train import metrics

REPORT = ROOT / "results/v31"


def measure(cases, bundle, extractor):
    frame = pd.DataFrame([extractor(url) for url in cases.url])
    if list(frame) != bundle["feature_columns"]:
        raise ValueError("Sai lược đồ mô hình")
    raw = bundle["pipeline"].predict_proba(frame)[:, 0]
    return calibrated(raw, bundle["calibration"])


def evaluate(path):
    data = external.read(path)
    manifest = external.OUT / "manifest.csv"
    if sha(manifest) != json.loads((external.OUT / "metadata.json").read_text())["manifest_sha256"]:
        raise ValueError("Sai manifest")
    previous = pd.read_csv(manifest).set_index("source_index")
    old = data.loc[previous.index]
    if not old.label.equals(previous.label):
        raise ValueError("Sai nhãn")
    cases = pd.concat([pd.read_csv(ROOT / "tests/regression" / name)
                       for name in ("legitimate_websites.csv", "deep_links.csv")], ignore_index=True)
    blocked = set(source()[0].URL.map(group)) | set(cases.url.map(group)) | set(old.url.map(group))
    fresh, _ = external.select(data, blocked, 1000)
    new = data.loc[fresh.source_index]
    if set(new.url.map(group)) & blocked or new.url.map(group).nunique() != 2000:
        raise ValueError("Trùng miền ngoài")
    legacy = OUT / "baseline/url.joblib"
    if sha(legacy) != json.loads((legacy.parent / "registry.json").read_text())["available"]["url"]:
        raise ValueError("Sai mô hình đối chứng")
    if sha(V3_DIR / "url.joblib") != json.loads((REPORT / "training.json").read_text())["sha256"]:
        raise ValueError("Sai mô hình phục vụ")
    rows, scores, triage = [], [], []
    regression = cases[["case", "name", "expected"]].copy()
    for version, model, fn in [("v30", joblib.load(legacy), extract_url_features_v3),
                               ("v31", load_v3("url"), extract)]:
        threshold = model["threshold"]
        case_prob = measure(cases, model, fn)
        regression[version] = (case_prob < threshold).astype(int)
        if version == "v31":
            review = model["review_threshold"]
            regression["verdict"] = [verdict(p, review, threshold) for p in case_prob]
        for name, frame in [("previous", old), ("fresh", new)]:
            prob = measure(frame, model, fn)
            scores.append(dict(sample=name, version=version, **metrics(frame.label, prob, threshold)))
            if version == "v31":
                for label in (0, 1):
                    values = prob[frame.label == label]
                    triage.append(dict(sample=name, label=label, alert=sum(values >= threshold),
                        review=sum((values >= review) & (values < threshold)), below=sum(values < review)))
                if name == "fresh":
                    x = model["pipeline"]["imputer"].transform(pd.DataFrame([fn(u) for u in frame.url]))
                    tree = model["pipeline"]["model"]
                    phi = (tree.get_booster().predict(xgb.DMatrix(x), pred_contribs=True)
                           if hasattr(tree, "get_booster") else tree.booster_.predict(x, pred_contrib=True))
                    importance = pd.Series(np.abs(phi[:, :-1]).mean(axis=0), index=x.columns)
                    importance.sort_values(ascending=False).rename("mean_abs_shap").to_csv(
                        REPORT / "importance.csv", index_label="feature")
            deep = frame.url.map(lambda url: urlsplit(url).path not in ("", "/"))
            length = frame.url.str.len()
            for kind, mask in [("root", ~deep), ("path", deep), ("1-49", length < 50),
                               ("50-99", length.between(50, 99)), ("100+", length >= 100)]:
                fp = mask & frame.label.eq(1)
                tp = mask & frame.label.eq(0)
                flags = prob >= threshold
                rows.append(dict(sample=name, version=version, segment=kind,
                                 legitimate=fp.sum(), fp=(fp & flags).sum(),
                                 phishing=tp.sum(), tp=(tp & flags).sum()))
    for name, records in [("fresh_manifest", fresh), ("external", scores),
                          ("segments", rows), ("triage", triage), ("regression", regression)]:
        pd.DataFrame(records).to_csv(REPORT / (name + ".csv"), index=False)


if __name__ == "__main__":
    evaluate(external.input_path())
