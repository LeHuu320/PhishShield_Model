"""Kiểm tra các đường dự đoán ngoại tuyến, không thăm dò Internet."""
from fastapi import APIRouter, HTTPException, Request

from app.services.prediction_v3 import predict_row
from app.services.feature_pipeline_v3 import from_snapshot

router = APIRouter()


def summary(role, result):
    if (result.get("configuration") != role or result.get("phishing_probability") is None
            or result.get("explanation_method") != "TreeSHAP" or not result.get("explanation")):
        raise HTTPException(status_code=503, detail={
            "status": "unhealthy", "configuration": role,
            "message": "Không dự đoán hoặc giải thích được. Kiểm tra mô hình và requirements.txt.",
        })
    return dict(name=result["model_name"], configuration=role, feature_count=result["feature_count"],
                version=result["model_version"], loaded=True, inference_checked=True)


@router.get("/health")
def health_check(request: Request):
    preview = request.app.state.v34
    url = "https://example.org/health"
    models = {}
    page = dict(body="<html><title>Example</title><p>Test</p></html>", status=200,
                content_type="text/html", history=[])
    network = dict(rdap={"objectClassName": "domain", "ldhName": "example.org",
                        "events": [{"eventAction":"registration","eventDate":"2020-01-01T00:00:00Z"}]},
                   records={"A": {"status":"ok","count":1,"ttl":120}})
    cases = [("main", dict(page=page, **network)), ("page", dict(page=page))]
    if preview or request.app.state.v35:
        cases.append(("network", network))
    for role, kwargs in cases:
        row = from_snapshot(url, "2026-01-01T00:00:00Z", **kwargs)
        models[role] = summary(role, predict_row(row, v34=preview, v35=request.app.state.v35))
    return dict(status="healthy", version=request.app.version, model=models["main"], models=models,
                check="offline", live_network_checked=False)
