"""Task 11. So sánh ngoại tuyến trên cùng HTML, không lưu URL con hay nội dung."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import sys
import re
from unittest.mock import patch

import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app.services import html_dom_feature_extractor as legacy
from backend.app.services.html_features_v3 import CANDIDATES, COLUMNS, extract_html_features_v3, from_response


def read_csv(path):
    with path.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def export_candidates(folder, output):
    """Mỗi JSON ứng với một bản ghi, không tra cứu nhãn hoặc nối với CSV cũ."""
    output.mkdir(parents=True, exist_ok=True)
    files = sorted(folder.glob("*.json"))
    if not files:
        raise ValueError("Không có siêu dữ liệu HTML")
    with (output / "candidates.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["case", "utc", "status", "sha256", *CANDIDATES],
                                lineterminator="\n")
        writer.writeheader()
        for path in files:
            if not re.fullmatch(r"[A-Za-z0-9_-]+", path.stem):
                raise ValueError("Mã bản ghi không hợp lệ")
            info = json.loads(path.read_text(encoding="utf-8"))
            body = path.with_suffix(".html")
            raw = body.read_bytes() if body.exists() else None
            digest = hashlib.sha256(raw).hexdigest() if raw is not None else ""
            content = raw.decode(info["encoding"], errors="replace") if raw is not None else None
            obs = extract_html_features_v3(info["url"], content, status=info["status"],
                                           content_type=info["content_type"], history=info.get("history"))
            writer.writerow(dict(case=path.stem, utc=info["utc"], status=obs.status, sha256=digest,
                                 **{k: obs.features[k] for k in CANDIDATES}))


def compare(folder, output):
    cases = read_csv(ROOT / "tests/regression/legitimate_websites.csv")
    old = {r["case"]: r["html_sha256"] for r in read_csv(
        ROOT / "results/regression/snapshot_vectors.csv")}
    metadata, vectors = [], []
    for case in cases:
        key = case["case"]
        info = json.loads((folder / f"{key}.json").read_text(encoding="utf-8"))
        if info["url"] != case["url"] or info["history"] != []:
            raise ValueError(f"{key} cần đúng URL gốc và không chuyển hướng")
        response = requests.Response()
        response._content = (folder / f"{key}.html").read_bytes()
        response.encoding = info["encoding"]
        response.status_code = info["status"]
        response.headers["Content-Type"] = info["content_type"]
        digest = hashlib.sha256(response.content).hexdigest()
        args = (response, info["history"], info["url"])
        with patch.object(legacy, "_safe_fetch", return_value=args), \
             patch.object(legacy, "_is_public_host", return_value=False), \
             patch.object(requests.Session, "request", side_effect=AssertionError("offline")):
            v2 = legacy.extract_html_dom_features(info["url"])
            v3 = from_response(*args)
            training = extract_html_features_v3(
                info["url"], response.content.decode(response.encoding, errors="replace"),
                history=[], status=info["status"], content_type=info["content_type"])
        if training != v3:
            raise ValueError(f"{key} khác kết quả Backend")
        metadata.append(dict(case=key, utc=info["utc"], encoding=response.encoding,
                             status=response.status_code, bytes=len(response.content),
                             sha256=digest, same_task09=digest == old[key], html_status=v3.status,
                             ignored_refs=v3.ignored_refs, changed=sum(v2[k] != v3.features[k] for k in COLUMNS)))
        for version, values in [("v2", v2), ("v3", v3.features)]:
            vectors.append(dict(case=key, version=version, **values))
    output.mkdir(parents=True, exist_ok=True)
    write_csv(output / "snapshots.csv", metadata)
    write_csv(output / "vectors.csv", vectors)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--output", type=Path, default=ROOT / "results/html_v3")
    parser.add_argument("--export-only", action="store_true")
    args = parser.parse_args()
    if not args.export_only:
        compare(args.folder, args.output)
    export_candidates(args.folder, args.output)
