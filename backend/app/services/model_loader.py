"""Chỉ nạp các mô hình trong danh mục V3."""
import hashlib
import json
import math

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

@lru_cache(maxsize=2)
def load_v3(role):
    if role not in PROFILES:
        raise ValueError("Cấu hình V3.3 không hợp lệ")
    registry = json.loads((V3_DIR / "registry.json").read_text(encoding="utf-8"))
    if (registry["version"] != multi.VERSION or registry["promoted"] is not True
            or set(registry["models"]) != set(PROFILES)):
        raise ValueError("Sai danh mục V3.3")
    entry = registry["models"][role]
    path = V3_DIR / f"{role}.joblib"
    if (tuple(entry["features"]) != PROFILES[role] or entry["family"] != "LGB"
            or hashlib.sha256(path.read_bytes()).hexdigest() != entry["sha256"]):
        raise ValueError("Sai đặc trưng hoặc mã băm mô hình V3.3")
    bundle = _load_and_validate(path, role, PROFILES[role])
    if (bundle["configuration"] != role or bundle["version"] != multi.VERSION
            or bundle["model_name"] != "LGBMClassifier"
            or bundle["calibration"] != entry["calibration"]
            or not 0 <= bundle["review_threshold"] == entry["review"] <= bundle["threshold"] == entry["threshold"]):
        raise ValueError("Sai cấu hình mô hình V3.3")
    params = bundle["calibration"]
    if not (math.isfinite(params["intercept"]) and 0 < params["slope"] < math.inf):
        raise ValueError("Sai tham số hiệu chỉnh V3")
    return bundle


@lru_cache(maxsize=3)
def load_v34(role):
    from .schema_v34 import PROFILES as profiles, VERSION
    return _load_candidate(role, ROOT/"results/v34", profiles, VERSION)


@lru_cache(maxsize=3)
def load_v35(role):
    from .schema_v35 import PROFILES as profiles, VERSION
    return _load_candidate(role, ROOT/"results/v35", profiles, VERSION)


def _load_candidate(role, directory, profiles, version):
    if role not in ("main", "page", "network"):
        raise ValueError("Cấu hình không phục vụ trong bản đánh giá")
    registry = json.loads((directory / "registry.json").read_text(encoding="utf-8"))
    entry = registry["models"][role]
    path = directory / (role + ".joblib")
    if (registry["version"] != version or registry["promoted"] is not False
            or tuple(entry["features"]) != profiles[role]
            or hashlib.sha256(path.read_bytes()).hexdigest() != entry["sha256"]):
        raise ValueError("Sai danh mục hoặc mã băm bản đánh giá")
    model = _load_and_validate(path, role, profiles[role])
    params = model["calibration"]
    if (model["configuration"] != role or model["version"] != version
            or model["model_name"] != "LGBMClassifier" or params != entry["calibration"]
            or not (math.isfinite(params["intercept"]) and 0 < params["slope"] < math.inf)
            or not 0 <= model["review_threshold"] == entry["review"] <= model["threshold"] == entry["threshold"]):
        raise ValueError("Sai cấu hình đánh giá")
    return model
