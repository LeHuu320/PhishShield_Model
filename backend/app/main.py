
from fastapi import FastAPI
from app.version import APP_VERSION, APP_SERIES

from app.api.routes import health, research_v3, history


app = FastAPI(
    title="PhishShield AI API",
    description="API hỗ trợ phát hiện website lừa đảo bằng Machine Learning.",
    version=APP_VERSION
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


app.include_router(research_v3.router, prefix="/api/v3", tags=[f"PhishShield V{APP_SERIES}"])
app.include_router(history.router, prefix="/api/history", tags=["History"])
