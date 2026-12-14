"""Tái lập mốc V3.2 ngoại tuyến cho các báo cáo nghiên cứu."""
import hashlib
import json
import math
from functools import lru_cache

import pandas as pd

from backend.app.services.model_loader import ROOT, _load_and_validate
from backend.app.services.multisource_v3 import HOST, PAGE, NET, has_network
from backend.app.services.calibration_v3 import calibrated
from backend.app.services.prediction_v3 import verdict

V3_DIR = ROOT / "results/v32/baseline"
VERSION = "3.2.0"
PROFILES = {"main": HOST + PAGE + NET, "network": HOST + NET,
            "page": HOST + PAGE}
# Các gói đã huấn luyện mang mã băm gốc, bao gồm cả đối chứng ngoại tuyến.
DIGEST = "caff5ebb8e44bd33c731d589f79350fa6b642ced3ca7cd06fd0f91a5d61b2b8c"


@lru_cache(maxsize=3)
def load_v3(role):
    if role not in PROFILES:
        raise ValueError("Cấu hình V3 không hợp lệ")
    filename = "multi.json"
    registry = json.loads((V3_DIR / filename).read_text(encoding="utf-8"))
    if registry["version"] != VERSION or registry["schema_sha256"] != DIGEST:
        raise ValueError("Sai phiên bản danh mục V3")
    if role not in registry["available"]:
        if role in registry.get("unavailable", {}):
            return None
        raise ValueError("Thiếu cấu hình trong danh mục")
    path = V3_DIR / f"{role}.joblib"
    if hashlib.sha256(path.read_bytes()).hexdigest() != registry["available"][role]:
        raise ValueError("Sai mã băm mô hình V3")
    bundle = _load_and_validate(path, role, PROFILES[role])
    if (bundle["configuration"] != role or bundle["version"] != VERSION or
            bundle["schema_sha256"] != DIGEST or bundle["research_only"] is not True):
        raise ValueError("Sai cấu hình mô hình V3")
    if not 0 <= bundle["review_threshold"] <= bundle["threshold"]:
        raise ValueError("Ngưỡng kiểm tra V3 không hợp lệ")
    params = bundle["calibration"]
    if not (math.isfinite(params["intercept"]) and 0 < params["slope"] < math.inf):
        raise ValueError("Sai tham số hiệu chỉnh V3")
    return bundle


def predict_row(row):
    page = row.quality["html_status"] == "ok" and all(row.features[k] is not None for k in PAGE)
    network = has_network(row.features)
    if not page and not network:
        return dict(configuration=None, verdict="insufficient_data", phishing_probability=None)
    role = ("main" if network else "page") if page else "network"
    bundle = load_v3(role)
    frame = pd.DataFrame([row.features], columns=PROFILES[role], dtype=float)
    raw = float(bundle["pipeline"].predict_proba(frame)[0, 0])
    score = float(calibrated(raw, bundle["calibration"]))
    return dict(configuration=role, phishing_probability=score,
                verdict=verdict(score, bundle["review_threshold"], bundle["threshold"]))
