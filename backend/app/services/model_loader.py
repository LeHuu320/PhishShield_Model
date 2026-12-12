"""Nạp V2 theo lược đồ cũ và V3 theo từng cấu hình trong danh mục."""
import hashlib
import json
import math

from .feature_pipeline_v3 import COLUMNS, DIGEST, GROUPS, VERSION
from .phishshield_feature_extractor import ALL_FEATURE_COLUMNS
from functools import lru_cache
from pathlib import Path
import joblib

ROOT = Path(__file__).resolve().parents[3]
MODEL_DIR = ROOT / "PhishShield_Week4_Model_Training_V2_Results"
MAIN_MODEL_PATH = MODEL_DIR / "phishshield_main_model_v2.joblib"
BACKUP_MODEL_PATH = MODEL_DIR / "phishshield_backup_model_v2.joblib"
EXPECTED_LABEL_MAPPING = {0: "Phishing", 1: "Legitimate"}
V3_DIR = ROOT / "backend/models/v3"
PROFILES = {"main": COLUMNS, "network": GROUPS["url"] + GROUPS["rdap"] + GROUPS["dns"],
            "url": GROUPS["url"]}

def _load_and_validate(path: Path, role: str, expected=None) -> dict:
    if not path.is_file():
        raise FileNotFoundError(f"Không tìm thấy artifact {role}: {path}")
    bundle = joblib.load(path)
    required = {"pipeline", "feature_columns", "label_mapping", "model_name", "configuration", "threshold"}
    if not isinstance(bundle, dict) or required - set(bundle):
        raise ValueError(f"Artifact {role} không đúng schema: thiếu {sorted(required - set(bundle or {}))}")
    columns = bundle["feature_columns"]
    if expected is None:
        if len(columns) != len(ALL_FEATURE_COLUMNS) or set(columns) != set(ALL_FEATURE_COLUMNS):
            raise ValueError("Sai tên cột V2")
    elif tuple(columns) != expected:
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

@lru_cache(maxsize=1)
def load_model_bundle() -> dict:
    """Giữ tương thích tên hàm cũ; trả về bundle V2 chính."""
    return _load_and_validate(MAIN_MODEL_PATH, "main")

@lru_cache(maxsize=1)
def load_backup_model_bundle() -> dict:
    return _load_and_validate(BACKUP_MODEL_PATH, "backup")


@lru_cache(maxsize=3)
def load_v3(role):
    if role not in PROFILES:
        raise ValueError("Cấu hình V3 không hợp lệ")
    registry = json.loads((V3_DIR / "registry.json").read_text(encoding="utf-8"))
    if registry["version"] != VERSION or registry["schema_sha256"] != DIGEST:
        raise ValueError("Sai phiên bản danh mục V3")
    if role not in registry["available"]:
        if role in registry["unavailable"]:
            return None
        raise ValueError("Thiếu cấu hình trong danh mục")
    path = V3_DIR / f"{role}.joblib"
    if hashlib.sha256(path.read_bytes()).hexdigest() != registry["available"][role]:
        raise ValueError("Sai mã băm mô hình V3")
    bundle = _load_and_validate(path, role, PROFILES[role])
    if (bundle["configuration"] != role or bundle["version"] != VERSION or
            bundle["schema_sha256"] != DIGEST or bundle["research_only"] is not True):
        raise ValueError("Sai cấu hình mô hình V3")
    params = bundle["calibration"]
    if not (math.isfinite(params["intercept"]) and 0 < params["slope"] < math.inf):
        raise ValueError("Sai tham số hiệu chỉnh V3")
    return bundle
