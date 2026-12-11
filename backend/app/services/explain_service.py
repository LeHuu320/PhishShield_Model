"""Local TreeSHAP explanations for the XGBoost V2 primary model."""
import numpy as np
import pandas as pd
import xgboost as xgb

FEATURE_LABELS = {
    "NoOfExternalRef": "Số liên kết tham chiếu đến website bên ngoài",
    "NoOfSelfRef": "Số liên kết nội bộ",
    "NoOfEmptyRef": "Số liên kết rỗng",
    "IsHTTPS": "Website có sử dụng HTTPS",
    "DomainAgeDays": "Tuổi tên miền (ngày)",
    "DomainExpirationDays": "Số ngày đến khi tên miền hết hạn",
    "HasExternalFormSubmit": "Biểu mẫu gửi dữ liệu sang tên miền khác",
    "IsDomainIP": "Tên miền có sử dụng địa chỉ IP",
    "NoOfSubDomain": "Số lượng cấp tên miền phụ",
    "HasPasswordField": "Có trường nhập mật khẩu",
}

def explain_prediction(bundle: dict, features: dict, top_k: int = 8) -> list[dict]:
    """Return signed SHAP contributions in model-margin space.

    Positive contribution pushes toward class 1 (Legitimate); negative pushes
    toward class 0 (Phishing). Values are not probabilities or causal claims.
    """
    pipe = bundle["pipeline"]
    columns = bundle["feature_columns"]
    frame = pd.DataFrame([{name: features.get(name) for name in columns}], columns=columns)
    transformed = pipe.named_steps["imputer"].transform(frame)
    names = list(pipe.named_steps["imputer"].get_feature_names_out(columns))
    model = pipe.named_steps["model"]
    if model.__class__.__name__ != "XGBClassifier":
        return []
    contributions = model.get_booster().predict(
        xgb.DMatrix(transformed, feature_names=names), pred_contribs=True
    )[0]
    values = np.asarray(transformed)[0]
    items = []
    for name, value, contribution in zip(names, values, contributions[:-1]):
        if name.endswith("_missing"):
            display_name = name.replace("_missing", " (thiếu dữ liệu)")
            numeric_value = float(value)
        else:
            display_name = name
            numeric_value = float(value)
        signed = float(contribution)
        items.append({
            "feature": name,
            "display_name": FEATURE_LABELS.get(name, display_name),
            "value": numeric_value,
            "contribution": signed,
            "direction": "legitimate" if signed > 0 else "phishing" if signed < 0 else "neutral",
            "impact": abs(signed),
        })
    return sorted(items, key=lambda item: item["impact"], reverse=True)[:top_k]
