"""Load the validated V2 main and backup model bundles."""
from functools import lru_cache
from pathlib import Path
import joblib

ROOT = Path(__file__).resolve().parents[3]
MODEL_DIR = ROOT / "PhishShield_Week4_Model_Training_V2_Results"
MAIN_MODEL_PATH = MODEL_DIR / "phishshield_main_model_v2.joblib"
BACKUP_MODEL_PATH = MODEL_DIR / "phishshield_backup_model_v2.joblib"
EXPECTED_LABEL_MAPPING = {0: "Phishing", 1: "Legitimate"}
EXPECTED_FEATURE_COUNT = 66

def _load_and_validate(path: Path, role: str) -> dict:
    if not path.is_file():
        raise FileNotFoundError(f"Không tìm thấy artifact {role}: {path}")
    bundle = joblib.load(path)
    required = {"pipeline", "feature_columns", "label_mapping", "model_name", "configuration", "threshold"}
    if not isinstance(bundle, dict) or required - set(bundle):
        raise ValueError(f"Artifact {role} không đúng schema: thiếu {sorted(required - set(bundle or {}))}")
    columns = bundle["feature_columns"]
    if len(columns) != EXPECTED_FEATURE_COUNT or len(set(columns)) != EXPECTED_FEATURE_COUNT:
        raise ValueError(f"Artifact {role} phải có đúng 66 đặc trưng duy nhất.")
    if bundle["label_mapping"] != EXPECTED_LABEL_MAPPING:
        raise ValueError(f"Ánh xạ nhãn của {role} không hợp lệ.")
    pipeline = bundle["pipeline"]
    if not hasattr(pipeline, "predict_proba") or not {"imputer", "model"}.issubset(pipeline.named_steps):
        raise ValueError(f"Pipeline {role} không hợp lệ.")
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
