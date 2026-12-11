import pandas as pd

from app.services.model_loader import load_model_bundle, load_backup_model_bundle
from app.services.phishshield_feature_extractor import extract_all_features
from app.services.explain_service import explain_prediction

def _probabilities(bundle: dict, features: dict):
    columns = bundle["feature_columns"]
    missing = set(columns) - set(features)
    extra = set(features) - set(columns)
    if missing or extra:
        raise ValueError({"missing_features": sorted(missing), "extra_features": sorted(extra)})
    frame = pd.DataFrame([{name: features[name] for name in columns}], columns=columns)
    model = bundle["pipeline"]
    probabilities = model.predict_proba(frame)[0]
    classes = list(model.named_steps["model"].classes_)
    by_class = {int(label): float(prob) for label, prob in zip(classes, probabilities)}
    p_phishing = by_class[0]
    threshold = float(bundle["threshold"])
    prediction = 0 if p_phishing >= threshold else 1
    return prediction, p_phishing, by_class[1]

def predict_website(features: dict):
    main = load_model_bundle()
    prediction, p_phishing, p_legitimate = _probabilities(main, features)
    backup_prediction = None
    backup_name = None
    disagreement = False
    try:
        backup = load_backup_model_bundle()
        backup_prediction, _, _ = _probabilities(backup, features)
        backup_name = backup["model_name"]
        disagreement = backup_prediction != prediction
    except Exception:
        # Backup is a resilience path, not an authority that silently overrides main.
        backup_name = "unavailable"

    risk = "High" if p_phishing >= 0.80 else "Medium" if p_phishing >= float(main["threshold"]) else "Low"
    try:
        explanation = explain_prediction(main, features)
    except Exception:
        explanation = []

    return {
        "prediction": prediction,
        "label": main["label_mapping"][prediction],
        "phishing_probability": p_phishing,
        "legitimate_probability": p_legitimate,
        "risk_level": risk,
        "model_name": main["model_name"],
        "decision_threshold": float(main["threshold"]),
        "backup_model_name": backup_name,
        "backup_prediction": backup_prediction,
        "model_disagreement": disagreement,
        "needs_manual_review": disagreement or not explanation,
        "explanation": explanation,
        "explanation_method": "TreeSHAP" if explanation else None,
        "explanation_note": "SHAP biểu thị mức đóng góp vào đầu ra mô hình, không chứng minh quan hệ nhân quả."
    }

def predict_website_from_url(url: str):
    if not url or not url.strip():
        raise ValueError("URL không được để trống.")
    normalized = url.strip()
    features = extract_all_features(normalized)
    if len(features) != 66:
        raise ValueError(f"Số lượng đặc trưng không hợp lệ: {len(features)}; yêu cầu 66.")
    result = predict_website(features)
    result["url"] = normalized
    return result
