import secrets
import sqlite3
from typing import Literal

from fastapi import APIRouter, Cookie, HTTPException, Request, Response
from starlette.concurrency import run_in_threadpool

from app.api.routes.prediction import predict_url
from app.api.routes.research_v3 import predict_url_research
from app.schemas.prediction import URLPredictionRequest
from app.services import history

router = APIRouter()


@router.post("/check")
async def check(body: URLPredictionRequest, mode: Literal["v2", "v3"], request: Request,
                response: Response, ps_history: str | None = Cookie(None)):
    result = (await predict_url_research(body) if mode == "v3"
              else await run_in_threadpool(predict_url, body))
    token = ps_history or secrets.token_urlsafe(32)
    response.headers["Cache-Control"] = "no-store"
    try:
        await run_in_threadpool(history.save, token, body.url, mode, result)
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
