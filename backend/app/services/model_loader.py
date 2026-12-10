
from functools import lru_cache
from pathlib import Path

import joblib


# Xác định đường dẫn đến file mô hình
MODEL_PATH = (
    Path(__file__).resolve().parents[2]
    / "models"
    / "selected_model_xgboost.joblib"
)

# Số lượng đặc trưng đầu vào của mô hình
EXPECTED_FEATURE_COUNT = 66

# Ánh xạ nhãn phân loại
EXPECTED_LABEL_MAPPING = {
    0: "Phishing",
    1: "Legitimate"
}

# Các thành phần bắt buộc trong file mô hình
REQUIRED_KEYS = {
    "pipeline",
    "feature_columns",
    "label_mapping",
    "model_name",
    "configuration"
}


@lru_cache(maxsize=1)
def load_model_bundle():
    """
    Nạp mô hình XGBoost và kiểm tra cấu trúc dữ liệu.
    Chỉ nạp một lần trong mỗi tiến trình Backend.
    """

    # Kiểm tra file mô hình có tồn tại hay không
    if not MODEL_PATH.is_file():
        raise FileNotFoundError(
            f"Không tìm thấy file mô hình: {MODEL_PATH}"
        )

    # Nạp mô hình đã huấn luyện
    # Chỉ sử dụng file mô hình đáng tin cậy do dự án tạo ra.
    bundle = joblib.load(MODEL_PATH)

    # Kiểm tra cấu trúc file
    if not isinstance(bundle, dict):
        raise TypeError("File mô hình không đúng định dạng.")

    missing_keys = REQUIRED_KEYS - set(bundle.keys())

    if missing_keys:
        raise ValueError(
            f"File mô hình thiếu các thành phần: {missing_keys}"
        )

    # Kiểm tra danh sách đặc trưng
    feature_columns = bundle["feature_columns"]

    if len(feature_columns) != EXPECTED_FEATURE_COUNT:
        raise ValueError(
            f"Mô hình yêu cầu {EXPECTED_FEATURE_COUNT} đặc trưng, "
            f"nhưng nhận được {len(feature_columns)}."
        )

    if len(set(feature_columns)) != EXPECTED_FEATURE_COUNT:
        raise ValueError("Danh sách đặc trưng có tên bị trùng.")

    # Kiểm tra ánh xạ nhãn
    if bundle["label_mapping"] != EXPECTED_LABEL_MAPPING:
        raise ValueError("Ánh xạ nhãn không khớp với cấu hình dự án.")

    # Kiểm tra Pipeline
    pipeline = bundle["pipeline"]

    if not hasattr(pipeline, "predict"):
        raise TypeError("Pipeline không có phương thức predict.")

    if not hasattr(pipeline, "predict_proba"):
        raise TypeError("Pipeline không có phương thức predict_proba.")

    if getattr(pipeline, "n_features_in_", None) != EXPECTED_FEATURE_COUNT:
        raise ValueError("Số lượng đặc trưng của Pipeline không hợp lệ.")

    # Kiểm tra các bước bên trong Pipeline
    if not {"imputer", "model"}.issubset(pipeline.named_steps.keys()):
        raise ValueError("Pipeline thiếu bước imputer hoặc model.")

    # Kiểm tra thứ tự lớp phân loại
    classes = pipeline.named_steps["model"].classes_

    if list(classes) != [0, 1]:
        raise ValueError("Thứ tự lớp phân loại không đúng.")

    print("Đã nạp mô hình thành công.")
    print(f"Tên mô hình: {bundle['model_name']}")
    print(f"Cấu hình: {bundle['configuration']}")
    print(f"Số lượng đặc trưng: {len(feature_columns)}")

    return bundle
