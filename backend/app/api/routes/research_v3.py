"""API nghiên cứu V3. Hỗ trợ quan sát công khai khi có yêu cầu, không lưu URL thô trong cache hoặc log."""
import asyncio
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import logging
from threading import BoundedSemaphore, Lock
from time import monotonic

from fastapi import APIRouter, HTTPException
from app.schemas.prediction import URLPredictionRequest
from app.services.prediction_v3 import predict_url
from app.services.collect_v3 import predict_public

router = APIRouter()
logger = logging.getLogger(__name__)
TIMEOUT = 5.0
TTL = 60.0
CAPACITY = 256
_cache = OrderedDict()
_lock = Lock()
_pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="phishshield-v3")
_slots = BoundedSemaphore(8)


def clear_cache():
    with _lock:
        _cache.clear()


def _cached(key):
    with _lock:
        item = _cache.get(key)
        if item is not None:
            if item[0] > monotonic():
                _cache.move_to_end(key)
                return item[1]
            del _cache[key]
    return None


def _store(key, result):
    with _lock:
        _cache[key] = (monotonic() + TTL, result)
        _cache.move_to_end(key)
        if len(_cache) > CAPACITY:
            _cache.popitem(last=False)


@router.post("/predict-url")
async def predict_url_research(request: URLPredictionRequest):
    start = monotonic()
    key = sha256(request.url.strip().encode("utf-8")).digest()
    state = "miss"
    try:
        result = None if request.collect_public else _cached(key)
        if result is not None:
            state = "hit"
            return result
        if not _slots.acquire(blocking=False):
            state = "busy"
            raise HTTPException(status_code=503, detail="Hệ thống đang bận")
        try:
            future = _pool.submit(predict_public if request.collect_public else predict_url, request.url)
        except RuntimeError:
            _slots.release()
            raise HTTPException(status_code=503, detail="Dịch vụ chưa sẵn sàng") from None
        future.add_done_callback(lambda _: _slots.release())
        result = await asyncio.wait_for(asyncio.wrap_future(future), timeout=15.0 if request.collect_public else TIMEOUT)
        if not request.collect_public and result.get("explanation") and result.get("phishing_probability") is not None:
            _store(key, result)
        return result
    except asyncio.TimeoutError:
        state = "timeout"
        raise HTTPException(status_code=504, detail="Quá thời gian dự đoán") from None
    except ValueError:
        state = "invalid"
        raise HTTPException(status_code=422, detail="URL không hợp lệ") from None
    finally:
        logger.info("v3_request state=%s elapsed_ms=%.2f", state, 1000*(monotonic()-start))
