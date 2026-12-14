import secrets
import sqlite3

from fastapi import APIRouter, HTTPException, Cookie, Request, Response
from starlette.concurrency import run_in_threadpool

from app.api.routes.research_v3 import run_prediction
from app.schemas.prediction import URLPredictionRequest
from app.services import history

router = APIRouter()


@router.post("/check")
async def check(body: URLPredictionRequest, request: Request, response: Response,
                ps_history: str | None = Cookie(None)):
    if "mode" in request.query_params:
        raise HTTPException(422, "Không hỗ trợ chọn phiên bản")
    result = await run_prediction(body, request, compare=False)
    token = ps_history or secrets.token_urlsafe(32)
    response.headers["Cache-Control"] = "no-store"
    try:
        version = ("v" + request.app.version.rsplit(".", 1)[0] + "-") + (result.get("configuration") or "unavailable")
        await run_in_threadpool(history.save, token, body.url, version, result)
    except (sqlite3.Error, OSError, ValueError):
        return {**result, "saved": False}
    response.set_cookie("ps_history", token, httponly=True, samesite="strict",
                        secure=request.url.scheme == "https", path="/api/history", max_age=30*86400)
    return {**result, "saved": True}


@router.get("")
def recent(response: Response, ps_history: str | None = Cookie(None)):
    response.headers["Cache-Control"] = "no-store"
    return history.recent(ps_history) if ps_history else []


@router.delete("")
def clear(response: Response, ps_history: str | None = Cookie(None)):
    count = history.delete(ps_history) if ps_history else 0
    response.delete_cookie("ps_history", path="/api/history")
    return {"deleted": count}
