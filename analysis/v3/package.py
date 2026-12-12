"""Task 19. Đóng gói URL và đánh giá sau khi cố định mô hình, ngưỡng."""
import json
import joblib
import numpy as np
import pandas as pd

from backend.app.services.calibration_v3 import calibrated
from backend.app.services.feature_pipeline_v3 import DIGEST, VERSION
from backend.app.services.url_features_v3 import extract_url_features_v3
from .dataset import ROOT, COLUMNS, OUT, save, sha
from .splits import load
from .train import working_dir, winner, metrics
from .calibrate import reliability


def package(work):
    pipe = winner(work)
    config = json.loads((OUT / "calibration.json").read_text())
    if config["pipeline_sha256"] != sha(work / "winner.joblib"):
        raise ValueError("Sai bản hiệu chỉnh")
    columns = list(COLUMNS)
    threshold = config["selected"]["threshold"]
    pipe["model"].set_params(n_jobs=1)
    bundle = dict(pipeline=pipe, model_name=type(pipe["model"]).__name__, configuration="url",
                  threshold=threshold, calibration=config["params"], feature_columns=columns,
                  schema_sha256=DIGEST, version=VERSION, research_only=True,
                  label_mapping={0: "Phishing", 1: "Legitimate"})
    directory = ROOT / "backend/models/v3"
    directory.mkdir(exist_ok=True, parents=True)
    path = directory / "url.joblib"
    joblib.dump(bundle, path, compress=3)
    registry = dict(version=VERSION, schema_sha256=DIGEST, research_only=True,
                    available={"url": sha(path)}, unavailable={"network": "missing_verified_network",
                    "main": "missing_verified_html_and_network"})
    (directory / "registry.json").write_text(json.dumps(registry, indent=2) + "\n")
    saved = joblib.load(path)
    data = load()
    test = data[data.split == "test"]
    raw = saved["pipeline"].predict_proba(test[columns])[:, 0].astype(float)
    prob = calibrated(raw, saved["calibration"])
    score = metrics(test.label, prob, threshold)
    save("test.json", dict(rows=len(test), domains=test.domain_id.nunique(), metrics=score,
         before=reliability(test.label, raw), after=reliability(test.label, prob),
         historical_targets_met=score["accuracy"] >= .95 and score["f1"] >= .95 and score["fpr"] <= .01))
    cases = pd.read_csv(ROOT / "tests/regression/legitimate_websites.csv")
    def predict(urls):
        x = pd.DataFrame([extract_url_features_v3(u) for u in urls], columns=columns)
        return calibrated(saved["pipeline"].predict_proba(x)[:, 0], saved["calibration"])
    p = predict(cases.url)
    if not np.array_equal(p, predict(cases.url.str.removesuffix("/"))):
        raise ValueError("Điểm thay đổi theo dấu /")
    cases[["case", "name", "expected"]].assign(p_phishing=p, prediction=(p < threshold).astype(int)).to_csv(
        OUT / "regression.csv", index=False)


if __name__ == "__main__":
    package(working_dir())
