
from fastapi import FastAPI

from app.api.routes import health, prediction


app = FastAPI(
    title="PhishShield AI API",
    description="API hỗ trợ phát hiện website lừa đảo bằng Machine Learning.",
    version="1.0.0"
)


# API kiểm tra trạng thái Backend
app.include_router(
    health.router,
    prefix="/api",
    tags=["Health Check"]
)


# API dự đoán website
app.include_router(
    prediction.router,
    prefix="/api",
    tags=["Prediction"]
)


@app.get("/")
def root():
    return {
        "message": "Welcome to PhishShield AI Backend",
        "status": "running"
    }


from app.api.routes import research_v3
app.include_router(research_v3.router, prefix="/api/v3", tags=["V3 research"])
