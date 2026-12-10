
from fastapi import APIRouter, HTTPException

from app.schemas.prediction import (
    PredictionRequest,
    PredictionResponse,
    URLPredictionRequest,
    URLPredictionResponse
)

from app.services.prediction_service import (
    predict_website,
    predict_website_from_url
)
router = APIRouter()


@router.post(
    "/predict",
    response_model=PredictionResponse
)
def predict(request: PredictionRequest):
    """
    API dự đoán website Phishing hoặc Legitimate.
    """

    try:
        result = predict_website(request.features)
        return result

    except ValueError as error:
        raise HTTPException(
            status_code=422,
            detail=str(error)
        )

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Đã xảy ra lỗi trong quá trình dự đoán."
        )


@router.post(
    "/predict-url",
    response_model=URLPredictionResponse
)
def predict_url(request: URLPredictionRequest):
    """
    API dự đoán website trực tiếp từ URL.

    Backend tự động trích xuất 66 đặc trưng
    và sử dụng mô hình XGBoost để dự đoán.
    """

    try:
        result = predict_website_from_url(request.url)
        return result

    except ValueError as error:
        raise HTTPException(
            status_code=422,
            detail=str(error)
        )

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Đã xảy ra lỗi trong quá trình phân tích website."
        )