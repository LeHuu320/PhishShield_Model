"""Task 26. Đối chiếu cố định bằng URL, không thay đổi ngưỡng theo tập ngoài."""
import json
from urllib.parse import urlsplit

import joblib
import numpy as np
import pandas as pd

from backend.app.services.calibration_v3 import calibrated
from backend.app.services.model_loader import load_model_bundle, load_v3
from backend.app.services.url_feature_extractor import extract_url_features
from backend.app.services.url_features_v3 import extract_url_features_v3
from .dataset import ROOT, group, sha
from .external import OUT, read, input_path
from .train import metrics


def evaluate(path):
    manifest = OUT / "manifest.csv"
    if sha(manifest) != json.loads((OUT / "metadata.json").read_text())["manifest_sha256"]:
        raise ValueError("Sai mã băm manifest")
    chosen = pd.read_csv(manifest).set_index("source_index")
    cases = read(path).loc[chosen.index]
    if not cases.label.equals(chosen.label) or cases.url.map(group).nunique() != len(cases):
        raise ValueError("Sai nhãn hoặc trùng miền")
    old = pd.DataFrame([extract_url_features(u) for u in cases.url], dtype=float)
    new = pd.DataFrame([extract_url_features_v3(u) for u in cases.url])
    reference = joblib.load(ROOT / "results/regression/models/A.joblib")
    results = []
    for name, model, values in [("V2_main_missing", load_model_bundle(), old),
                                ("V2_A_url", reference, old), ("V3_url", load_v3("url"), new)]:
        x = values.reindex(columns=model["feature_columns"])
        prob = model["pipeline"].predict_proba(x)[:, 0]
        if name == "V3_url":
            prob = calibrated(prob, model["calibration"])
        if not np.isfinite(prob).all():
            raise ValueError("Điểm không hợp lệ")
        threshold = model["threshold"]
        results.append(dict(model=name, coverage=len(prob)/len(cases), missing=int(x.isna().sum(axis=1).max()),
                            **metrics(cases.label, prob, threshold)))
        chosen[name] = (prob < threshold).astype(int)
    chosen["non_root"] = cases.url.map(lambda u: urlsplit(u).path not in ("", "/"))
    chosen.groupby(["label", "non_root", "V3_url"]).size().rename("rows").to_csv(OUT / "paths.csv")
    chosen.to_csv(OUT / "predictions.csv")
    pd.DataFrame(results).to_csv(OUT / "metrics.csv", index=False)


if __name__ == "__main__":
    evaluate(input_path())
