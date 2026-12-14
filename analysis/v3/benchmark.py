"""Task 24. Đo toàn bộ HTTP trong tiến trình, không truy cập website."""
from unittest.mock import patch
from pathlib import Path
import sys
from time import perf_counter
import json
import numpy as np
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
from app.main import app
from app.services.prediction_v3 import predict_row
from app.services.feature_pipeline_v3 import from_snapshot

ENDPOINT = "/api/v3/predict-url"


def measure(client, url):
    start = perf_counter()
    response = client.post(ENDPOINT, json={"url": url})
    elapsed = (perf_counter()-start)*1000
    response.raise_for_status()
    data = response.json()
    if data["configuration"] != "main" or not data["explanation"]:
        raise RuntimeError("Không nhận được dự đoán và TreeSHAP")
    return elapsed, data


def run():
    fixture = ROOT / "tests/fixtures/pipeline_v3.jsonl"
    case = json.loads(fixture.read_text(encoding="utf8").splitlines()[0])
    case.pop("case")
    url = case.pop("url")
    def replay(address):
        return predict_row(from_snapshot(address, **case))

    with patch("app.api.routes.research_v3.predict_public", replay), TestClient(app) as client:
        first, expected = measure(client, url)
        timings = []
        for _ in range(30):
            elapsed, data = measure(client, url)
            if data != expected:
                raise RuntimeError("Kết quả phát lại không nhất quán")
            timings.append(elapsed)
    report = dict(method="FastAPI TestClient, offline replay V3.2 main, milliseconds",
                  first_request_ms=first, n=len(timings), median_ms=float(np.median(timings)),
                  p95_ms=float(np.percentile(timings, 95)), max_ms=max(timings))
    (ROOT / "results/v32/latency.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    run()
