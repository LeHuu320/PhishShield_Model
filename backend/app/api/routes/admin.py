"""Thống kê gộp lịch sử tự nguyện. Mặc định tắt."""
import os
import secrets
from fastapi import APIRouter, Header, HTTPException, Response

from app.services.history import stats

router = APIRouter()


@router.get("/stats")
def dashboard(response: Response, authorization: str | None = Header(None)):
    expected = os.getenv("PHISHSHIELD_ADMIN_TOKEN")
    if not expected:
        raise HTTPException(503, "Chưa cấu hình trang quản trị")
    if not secrets.compare_digest((authorization or "").encode(), ("Bearer " + expected).encode()):
        raise HTTPException(403, "Không có quyền xem thống kê")
    response.headers["Cache-Control"] = "no-store"
    return stats()
