"""API thử nghiệm, chỉ dùng URL. Trả rõ cấu hình và yêu cầu xem xét."""
from fastapi import APIRouter, HTTPException
from app.schemas.prediction import URLPredictionRequest
from app.services.prediction_v3 import predict_url

router = APIRouter()


@router.post("/predict-url")
def predict_url_research(request: URLPredictionRequest):
    try:
        return predict_url(request.url)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="URL không hợp lệ") from exc
