"""Kiểm tra độc lập gói phục vụ với số liệu đã ghi. Không chọn lại ngưỡng."""
import json
import pandas as pd
import numpy as np

from backend.app.services.calibration_v3 import calibrated
import joblib
from .dataset import sha
from .dataset import ROOT, OUT, group, source, save
from .splits import load
from .train import metrics


def verify():
    data = load()
    path = OUT / "baseline/url.joblib"
    if sha(path) != json.loads((OUT / "baseline/registry.json").read_text())["available"]["url"]:
        raise ValueError("Sai gói đối chứng")
    bundle = joblib.load(path)
    columns = bundle["feature_columns"]
    test = data[data.split.eq("test")]
    p = calibrated(bundle["pipeline"].predict_proba(test[columns])[:, 0], bundle["calibration"])
    measured = metrics(test.label, p, bundle["threshold"])
    recorded = json.loads((OUT / "test.json").read_text())["metrics"]
    if not all(np.isclose(measured[k], v, rtol=1e-8, atol=1e-9) for k, v in recorded.items()):
        raise ValueError("Điểm kiểm tra khác kết quả gói đã lưu")
    train = data.loc[data.split.eq("train"), columns].drop_duplicates()
    same = test[columns].merge(train, on=columns, how="left", indicator=True, validate="many_to_one")
    hits = same["_merge"].eq("both").to_numpy()
    errors = (p >= bundle["threshold"]) != test.label.eq(0).to_numpy()
    original, _ = source()
    groups = original.URL.loc[data.index].map(group)
    if data.split.groupby(groups).nunique().max() > 1:
        raise ValueError("Trùng miền giữa các tập")
    cases = pd.read_csv(ROOT / "tests/regression/legitimate_websites.csv")
    by_group = data.split.groupby(groups).first()
    case_sets = cases.url.map(group).map(by_group).fillna("absent")
    save("verification.json", dict(test_rows=len(test), overlap_domains=0,
         test_vectors_also_in_train=int(hits.sum()), errors_on_shared_vectors=int((hits & errors).sum()),
         errors_on_new_vectors=int((~hits & errors).sum()), regression_domains=dict(zip(cases.case, case_sets))))


if __name__ == "__main__":
    verify()
