"""Task 24. Đo toàn bộ HTTP trong tiến trình, không truy cập website."""
import csv
from pathlib import Path
import sys
from time import perf_counter
import json
import numpy as np
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
from app.main import app
from app.api.routes.research_v3 import clear_cache

ENDPOINT = "/api/v3/predict-url"


def measure(client, url):
    start = perf_counter()
    response = client.post(ENDPOINT, json={"url": url})
    elapsed = (perf_counter()-start)*1000
    response.raise_for_status()
    data = response.json()
    if data["configuration"] != "url" or not data["explanation"]:
        raise RuntimeError("Không nhận được dự đoán và TreeSHAP")
    return elapsed, data


def run():
    with (ROOT / "tests/regression/legitimate_websites.csv").open(encoding="utf-8") as f:
        cases = list(csv.DictReader(f))
    report = {"method": "FastAPI TestClient, URL only, sequential, in-process, milliseconds"}
    with TestClient(app) as client:
        clear_cache()
        report["first_request_ms"] = measure(client, cases[0]["url"])[0]
        for mode in ("uncached", "cached"):
            timings = []
            for case in cases:
                _, expected = measure(client, case["url"])
                for _ in range(30):
                    if mode == "uncached":
                        clear_cache()
                    elapsed, data = measure(client, case["url"])
                    if data != expected or data["prediction"] != int(case["expected"]):
                        raise RuntimeError("Sai hồi quy " + case["case"])
                    timings.append(elapsed)
            report[mode] = dict(n=len(timings), median_ms=float(np.median(timings)),
                                p95_ms=float(np.percentile(timings, 95)), max_ms=max(timings))
    (ROOT / "results/v3/latency.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    run()
