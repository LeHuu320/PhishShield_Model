"""Phát lại các trang mẫu cục bộ ở hai trạng thái nguồn DNS. Không dùng làm nhãn thật."""
from pathlib import Path
from tempfile import TemporaryDirectory
import csv
import os

import pandas as pd

from analysis.v33.dom import render
from backend.app.services.feature_pipeline_v3 import from_snapshot
from backend.app.services.prediction_v3 import predict_row


def replay(path):
    with path.open(encoding="utf8") as stream:
        for item in csv.DictReader(stream):
            url = "https://example.org/" + ("profile/" * 30 if item["case"] == "deep_link" else "")
            page = dict(body=item["body"], status=200, content_type="text/html", history=[])
            for dns in [False, True]:
                records = {"A": dict(status="ok", count=1, ttl=120)} if dns else None
                row = from_snapshot(url, "2026-01-01T00:00:00Z", page=page, records=records)
                old = predict_row(row)
                middle = predict_row(row, v34=True)
                new = predict_row(row, v35=True)
                yield dict(case=item["case"], stage=item["stage"], dns=dns,
                           limited=row.quality["limited_content"], v33=old["verdict"],
                           role=new["configuration"], v34=middle["verdict"], v35=new["verdict"],
                           model_verdict=new.get("model_verdict", new["verdict"]))


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "cases.csv"
        render(path, os.environ.get("PHISHSHIELD_CHROMIUM"))
        print(pd.DataFrame(replay(path)).to_csv(index=False), end="")
