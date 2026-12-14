"""Suy luận V3.3."""
import logging
import math

import pandas as pd

from .calibration_v3 import calibrated
from .model_loader import load_v3
from .multisource_v3 import VERSION, HOST, PAGE, PAGE_ONLY, NET, project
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
    if row is not None and not quality["eligible"]:
        result.update(verdict="insufficient_data", model_version=VERSION)
    for role in quality["eligible"]:
        try:
            bundle = load_v3(role)
            if bundle is None:
                continue
            names = bundle["feature_columns"]
            values = row.features
            frame = pd.DataFrame([project(values, names)], columns=names, dtype=float)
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
        groups = {
            "url": HOST, "html": PAGE if role == "main" else PAGE_ONLY,
            "rdap": NET[:7] if role != "page" else (), "dns": NET[7:] if role != "page" else ()}
        inputs = {key: {"observed": sum(values[k] is not None for k in fields), "total": len(fields)}
                  for key, fields in groups.items() if fields}
        complete = role == "main" and all(i["observed"] == i["total"] for i in inputs.values())
        result.update(inputs=inputs, needs_manual_review=action != "below", binary_alert=prob >= threshold,
                      review_threshold=review, verdict=action,
                      status="complete" if complete else "partial", configuration=role,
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
