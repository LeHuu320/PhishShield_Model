"""Suy luận V3 thử nghiệm."""
import logging
import math
from urllib.parse import urlsplit

import pandas as pd

from .calibration_v3 import calibrated
from .feature_pipeline_v3 import from_snapshot
from .model_loader import load_v3
from .quality_v3 import assess
from .explain_v3 import explain

logger = logging.getLogger(__name__)


def verdict(prob, review, threshold):
    if prob >= threshold:
        return "alert"
    return "review" if prob >= review else "below"


def predict_row(row):
    quality = assess(row)
    result = dict(status="inconclusive", verdict="unavailable", quality=quality, configuration=None,
                  prediction=None, phishing_probability=None, needs_manual_review=True,
                  explanation=[], research_only=True)
    for role in quality["eligible"]:
        try:
            bundle = load_v3(role)
            if bundle is None:
                continue
            names = bundle["feature_columns"]
            values = row.profile if role == "url" else row.features
            frame = pd.DataFrame([[values[k] for k in names]], columns=names)
            raw = float(bundle["pipeline"].predict_proba(frame)[0, 0])
            if not 0 <= raw <= 1:
                raise ValueError("Điểm không hợp lệ")
            prob = float(calibrated(raw, bundle["calibration"]))
            if not math.isfinite(prob):
                raise ValueError("Lỗi hiệu chỉnh")
        except Exception as exc:
            logger.warning("v3_model_failed role=%s error=%s", role, type(exc).__name__)
            continue
        threshold = float(bundle["threshold"])
        review = float(bundle.get("review_threshold", threshold))
        action = verdict(prob, review, threshold)
        result.update(review_threshold=review, verdict=action,
                      status="complete" if role == "main" else "partial", configuration=role,
                      prediction=None if action == "review" else int(prob < threshold), phishing_probability=prob,
                      model_version=bundle.get("version"), feature_count=len(names),
                      threshold=threshold, model_name=bundle["model_name"])
        try:
            result.update(explain(bundle, frame, raw))
        except Exception as exc:
            logger.warning("v3_explanation_failed role=%s error=%s", role, type(exc).__name__)
            result["explanation_method"] = None
        return result
    return result


def predict_url(url):
    """Đường dẫn thử nghiệm chỉ phân tích chuỗi URL, không kết nối tới website."""
    from datetime import datetime, timezone
    raw = url.strip()
    if not raw:
        raise ValueError("Thiếu URL")
    parsed = urlsplit(raw if "://" in raw else "http://" + raw)
    if not parsed.hostname or parsed.scheme not in ("http", "https"):
        raise ValueError("URL không hợp lệ")
    return predict_row(from_snapshot(raw, datetime.now(timezone.utc)))
