
from fastapi import FastAPI

from app.api.routes import health, research_v3, history


app = FastAPI(
    title="PhishShield AI API",
    description="API hỗ trợ phát hiện website lừa đảo bằng Machine Learning.",
    version="3.3.0"
)


# API kiểm tra trạng thái Backend
app.include_router(
    health.router,
    prefix="/api",
    tags=["Health Check"]
)


@app.get("/")
def root():
    return {
        "message": "Welcome to PhishShield AI Backend",
        "status": "running"
    }


app.include_router(research_v3.router, prefix="/api/v3", tags=["PhishShield V3.3"])
app.include_router(history.router, prefix="/api/history", tags=["History"])
