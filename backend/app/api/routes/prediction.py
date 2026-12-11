from fastapi import APIRouter, HTTPException
from app.schemas.prediction import PredictionRequest, PredictionResponse, URLPredictionRequest, URLPredictionResponse
from app.services.prediction_service import predict_website, predict_website_from_url

router = APIRouter()

@router.post("/predict", response_model=PredictionResponse)
def predict(request: PredictionRequest):
    try:
        return predict_website(request.features)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error))
    except Exception as error:
        raise HTTPException(status_code=500, detail="Đã xảy ra lỗi trong quá trình dự đoán.") from error

@router.post("/predict-url", response_model=URLPredictionResponse)
def predict_url(request: URLPredictionRequest):
    try:
        return predict_website_from_url(request.url)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error))
    except Exception as error:
        raise HTTPException(status_code=500, detail="Đã xảy ra lỗi trong quá trình phân tích website.") from error
