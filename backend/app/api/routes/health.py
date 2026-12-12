
from fastapi import APIRouter, HTTPException

from app.services.model_loader import load_v3


# Khởi tạo Router
router = APIRouter()


@router.get("/health")
def health_check():
    """
    Kiểm tra trạng thái hoạt động của Backend
    và khả năng nạp mô hình Machine Learning.
    """

    try:
        # Kiểm tra mô hình có thể được nạp và sử dụng
        bundle = load_v3("url")

        return {
            "status": "healthy",
            "message": "PhishShield AI Backend is running.",
            "model": {
                "name": bundle["model_name"],
                "configuration": bundle["configuration"],
                "feature_count": len(bundle["feature_columns"]),
                "version": bundle["version"],
                "loaded": True
            }
        }

    except Exception:
        # Trả về lỗi 503 nếu mô hình không sẵn sàng
        raise HTTPException(
            status_code=503,
            detail={
                "status": "unhealthy",
                "message": "Model is not available.",
            }
        )
