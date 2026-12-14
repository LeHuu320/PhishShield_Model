from fastapi import FastAPI

from app.api.routes import health, research_v3, history
from app.services.multisource_v3 import VERSION
from app.services.schema_v34 import VERSION as V34


def create_app(v34=False, v35=False):
    from app.services.schema_v35 import VERSION as V35
    if v34 and v35:
        raise ValueError("Chỉ chọn một phiên bản")
    api = FastAPI(title="PhishShield AI API",
                  description="API hỗ trợ phát hiện website giả mạo bằng học máy.",
                  version=V35 if v35 else V34 if v34 else VERSION)
    api.state.v34 = v34
    api.state.v35 = v35
    api.include_router(health.router, prefix="/api", tags=["Health Check"])
    api.include_router(research_v3.router, prefix="/api/v3", tags=["PhishShield"])
    api.include_router(history.router, prefix="/api/history", tags=["History"])

    @api.get("/")
    def root():
        return {"message": "Welcome to PhishShield AI Backend", "status": "running"}

    return api


app = create_app()
