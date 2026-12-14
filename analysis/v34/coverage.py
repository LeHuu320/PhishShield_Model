"""Tổng hợp chẩn đoán cục bộ, không xuất tên miền hoặc nội dung trang."""
import argparse
from collections import Counter
import json
from pathlib import Path

from diagnose_v3 import coverage


def summarize(report):
    rows = report["results"]
    result = dict(version=report["version"], **coverage(rows))
    for key in ("html", "render", "rdap", "limited_content"):
        result[key] = dict(Counter(str((r.get("collection") or {}).get(key, "unknown")) for r in rows))
    result["verdict"] = dict(Counter(r.get("verdict") or "unknown" for r in rows))
    if any("baseline" in r for r in rows):
        result["baseline"] = coverage([r.get("baseline") or {} for r in rows])
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("report", type=Path)
    args = cli.parse_args()
    print(json.dumps(summarize(json.loads(args.report.read_text(encoding="utf-8"))), indent=2))
