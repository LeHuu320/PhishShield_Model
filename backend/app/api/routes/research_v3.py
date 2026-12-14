"""Phân tích đa nguồn V3.3 và V3.4, không lưu URL trong nhật ký."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
import logging
from threading import BoundedSemaphore
from time import monotonic

from fastapi import APIRouter, HTTPException, Request
from app.schemas.prediction import URLPredictionRequest
from app.services.collect_v3 import predict_public

router = APIRouter()
logger = logging.getLogger(__name__)
TIMEOUT = 35.0
_pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="phishshield-v3")
_slots = BoundedSemaphore(8)


@router.post("/predict-url")
async def predict_url_research(request: URLPredictionRequest, http: Request):
    return await run_prediction(request, http, compare=True)


async def run_prediction(request, http, *, compare):
    start = monotonic()
    state = "collect"
    try:
        if not _slots.acquire(blocking=False):
            state = "busy"
            raise HTTPException(status_code=503, detail="Hệ thống đang bận")
        try:
            state_app = http.app.state
            kwargs = dict(v34=state_app.v34, v35=state_app.v35, compare=compare) if state_app.v34 or state_app.v35 else {}
            future = _pool.submit(predict_public, request.url, **kwargs)
        except RuntimeError:
            _slots.release()
            raise HTTPException(status_code=503, detail="Dịch vụ chưa sẵn sàng") from None
        future.add_done_callback(lambda _: _slots.release())
        return await asyncio.wait_for(asyncio.wrap_future(future), timeout=TIMEOUT)
    except asyncio.TimeoutError:
        state = "timeout"
        raise HTTPException(status_code=504, detail="Quá thời gian dự đoán") from None
    except ValueError:
        state = "invalid"
        raise HTTPException(status_code=422, detail="URL không hợp lệ") from None
    finally:
        logger.info("v3_request state=%s elapsed_ms=%.2f", state, 1000*(monotonic()-start))
