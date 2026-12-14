"""Chỉ nạp các mô hình trong danh mục V3."""
import hashlib
import json
import math

from . import profile_v3 as url_profile
from . import multisource_v3 as multi
from .multisource_v3 import PROFILES
from functools import lru_cache
from pathlib import Path
import joblib

ROOT = Path(__file__).resolve().parents[3]
EXPECTED_LABEL_MAPPING = {0: "Phishing", 1: "Legitimate"}
V3_DIR = ROOT / "backend/models/v3"

def _load_and_validate(path: Path, role: str, expected) -> dict:
    if not path.is_file():
        raise FileNotFoundError(f"Không tìm thấy artifact {role}: {path}")
    bundle = joblib.load(path)
    required = {"pipeline", "feature_columns", "label_mapping", "model_name", "configuration", "threshold"}
    if not isinstance(bundle, dict) or required - set(bundle):
        raise ValueError(f"Artifact {role} không đúng schema: thiếu {sorted(required - set(bundle or {}))}")
    columns = bundle["feature_columns"]
    if tuple(columns) != expected:
        raise ValueError("Sai thứ tự cột V3")
    if bundle["label_mapping"] != EXPECTED_LABEL_MAPPING:
        raise ValueError(f"Ánh xạ nhãn của {role} không hợp lệ.")
    pipeline = bundle["pipeline"]
    if not hasattr(pipeline, "predict_proba") or not {"imputer", "model"}.issubset(pipeline.named_steps):
        raise ValueError(f"Pipeline {role} không hợp lệ.")
    if list(pipeline["imputer"].feature_names_in_) != list(columns):
        raise ValueError("Bộ điền thiếu không khớp thứ tự cột")
    if list(pipeline.named_steps["model"].classes_) != [0, 1]:
        raise ValueError(f"Thứ tự lớp của {role} phải là [0, 1].")
    if not 0.0 <= float(bundle["threshold"]) <= 1.0:
        raise ValueError(f"Threshold của {role} nằm ngoài [0, 1].")
    return bundle

@lru_cache(maxsize=4)
def load_v3(role):
    if role not in PROFILES:
        raise ValueError("Cấu hình V3 không hợp lệ")
    schema = url_profile if role == "url" else multi
    filename = "registry.json" if role == "url" else "multi.json"
    registry = json.loads((V3_DIR / filename).read_text(encoding="utf-8"))
    if registry["version"] != schema.VERSION or registry["schema_sha256"] != schema.DIGEST:
        raise ValueError("Sai phiên bản danh mục V3")
    if role not in registry["available"]:
        if role in registry.get("unavailable", {}):
            return None
        raise ValueError("Thiếu cấu hình trong danh mục")
    path = V3_DIR / f"{role}.joblib"
    if hashlib.sha256(path.read_bytes()).hexdigest() != registry["available"][role]:
        raise ValueError("Sai mã băm mô hình V3")
    bundle = _load_and_validate(path, role, PROFILES[role])
    if (bundle["configuration"] != role or bundle["version"] != schema.VERSION or
            bundle["schema_sha256"] != schema.DIGEST or bundle["research_only"] is not True):
        raise ValueError("Sai cấu hình mô hình V3")
    if not 0 <= bundle["review_threshold"] <= bundle["threshold"]:
        raise ValueError("Ngưỡng kiểm tra V3 không hợp lệ")
    params = bundle["calibration"]
    if not (math.isfinite(params["intercept"]) and 0 < params["slope"] < math.inf):
        raise ValueError("Sai tham số hiệu chỉnh V3")
    return bundle
