"""Xác nhận chính mô hình đang phục vụ có thể dự đoán và giải thích."""
from fastapi import APIRouter, HTTPException

from app.services.prediction_v3 import predict_url

router = APIRouter()


@router.get("/health")
def health_check():
    # Mẫu cố định, không mở website và không dùng cache dự đoán của API.
    result = predict_url("https://example.org/health")
    if (result.get("configuration") != "url" or result.get("phishing_probability") is None
            or result.get("explanation_method") != "TreeSHAP" or not result.get("explanation")):
        raise HTTPException(status_code=503, detail={
            "status": "unhealthy",
            "message": "V3.1 chưa dự đoán hoặc giải thích được. Kiểm tra mô hình và requirements.txt.",
        })
    return {
        "status": "healthy",
        "message": "PhishShield AI Backend is running.",
        "model": {
            "name": result["model_name"],
            "configuration": result["configuration"],
            "feature_count": result["feature_count"],
            "version": result["model_version"],
            "loaded": True,
            "inference_checked": True,
        },
    }
