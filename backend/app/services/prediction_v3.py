"""Suy luận V3.3, V3.4 và V3.5."""
import logging
import math

import pandas as pd

from .calibration_v3 import calibrated
from .model_loader import load_v3, load_v34, load_v35
from . import schema_v35
from .schema_v34 import VERSION as V34
from .multisource_v3 import VERSION, HOST, PAGE, PAGE_ONLY, NET, project, has_network
from .quality_v3 import assess, assess_v34
from .explain_v3 import explain

logger = logging.getLogger(__name__)


def verdict(prob, review, threshold):
    if prob >= threshold:
        return "alert"
    return "review" if prob >= review else "below"


def predict_row(row, *, v34=False, v35=False):
    quality = assess_v34(row) if v34 else assess(row)
    if v35 and row is not None and not quality["eligible"]:
        if has_network(row.features):
            quality["eligible"] = ["network"]
    version = schema_v35.VERSION if v35 else V34 if v34 else VERSION
    result = dict(status="inconclusive", verdict="unavailable", quality=quality, configuration=None,
                  prediction=None, phishing_probability=None, needs_manual_review=True,
                  explanation=[], model_version=version, research_only=True)
    if row is not None and not quality["eligible"]:
        result.update(verdict="insufficient_data")
    for role in quality["eligible"]:
        try:
            loader = load_v35 if v35 else load_v34 if v34 else load_v3
            bundle = loader(role)
            if bundle is None:
                continue
            names = bundle["feature_columns"]
            values = schema_v35.observed(row) if v35 else row.features
            if v35:
                quality["masked"] = [k for k in names if values[k] is None and row.features[k] is not None]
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
        if ((v34 or v35) and role != "main") or (v35 and row.quality.get("limited_content")):
            # Các cấu hình phụ chưa được xác nhận để tự đưa ra quyết định.
            result["preliminary"] = True
            result["model_verdict"] = action
            action = "review"
        groups = {
            "url": HOST, "html": PAGE if role == "main" else PAGE_ONLY if role == "page" else (),
            "rdap": NET[:7] if role != "page" else (), "dns": NET[7:] if role != "page" else ()}
        if v35:
            groups = {key: tuple(k for k in fields if k in names) for key, fields in groups.items()}
        inputs = {key: {"observed": sum(values[k] is not None for k in fields), "total": len(fields)}
                  for key, fields in groups.items() if fields}
        complete = role == "main" and all(i["observed"] == i["total"] for i in inputs.values())
        result.update(inputs=inputs, needs_manual_review=action != "below", binary_alert=action == "alert",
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
