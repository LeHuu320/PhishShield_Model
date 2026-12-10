
import pandas as pd

from app.services.model_loader import load_model_bundle
from app.services.phishshield_feature_extractor import extract_all_features


def predict_website(features: dict):
    """
    Dự đoán website từ dữ liệu 66 đặc trưng.
    Sử dụng trực tiếp Pipeline đã huấn luyện.
    """

    # Lấy thông tin mô hình
    bundle = load_model_bundle()

    pipeline = bundle["pipeline"]
    feature_columns = bundle["feature_columns"]
    label_mapping = bundle["label_mapping"]

    # Kiểm tra các đặc trưng bị thiếu hoặc thừa
    expected_features = set(feature_columns)
    received_features = set(features.keys())

    missing_features = expected_features - received_features
    extra_features = received_features - expected_features

    if missing_features or extra_features:
        raise ValueError({
            "missing_features": sorted(missing_features),
            "extra_features": sorted(extra_features)
        })

    # Sắp xếp dữ liệu đúng thứ tự 66 đặc trưng
    ordered_features = {
        column: features[column]
        for column in feature_columns
    }

    # Chuyển dữ liệu thành DataFrame
    input_data = pd.DataFrame(
        [ordered_features],
        columns=feature_columns
    )

    # Thực hiện dự đoán
    prediction = int(pipeline.predict(input_data)[0])

    # Lấy xác suất dự đoán theo thứ tự lớp thực tế
    probabilities = pipeline.predict_proba(input_data)[0]

    classes = pipeline.named_steps["model"].classes_

    probability_by_class = {
        int(class_label): float(probability)
        for class_label, probability in zip(classes, probabilities)
    }

    phishing_probability = probability_by_class[0]
    legitimate_probability = probability_by_class[1]

    # Phân loại mức độ rủi ro theo xác suất Phishing
    if phishing_probability >= 0.8:
        risk_level = "High"
    elif phishing_probability >= 0.5:
        risk_level = "Medium"
    else:
        risk_level = "Low"

    return {
        "prediction": prediction,
        "label": label_mapping[prediction],
        "phishing_probability": phishing_probability,
        "legitimate_probability": legitimate_probability,
        "risk_level": risk_level,
        "model_name": bundle["model_name"]
    }

def predict_website_from_url(url: str):
    """
    Dự đoán website Phishing hoặc Legitimate trực tiếp từ URL.

    Quy trình:
    1. Kiểm tra URL đầu vào.
    2. Trích xuất 66 đặc trưng của website.
    3. Sử dụng Pipeline đã huấn luyện để dự đoán.
    4. Trả về kết quả dự đoán.
    """

    # Kiểm tra URL đầu vào
    if not url or not url.strip():
        raise ValueError("URL không được để trống.")

    # Chuẩn hóa khoảng trắng ở đầu và cuối URL
    url = url.strip()

    # Tự động trích xuất 66 đặc trưng
    features = extract_all_features(url)

    # Kiểm tra số lượng đặc trưng được trích xuất
    if len(features) != 66:
        raise ValueError(
            f"Số lượng đặc trưng không hợp lệ: "
            f"nhận được {len(features)}, yêu cầu 66."
        )

    # Sử dụng hàm dự đoán hiện tại
    result = predict_website(features)

    # Bổ sung URL vào kết quả
    result["url"] = url

    return result
