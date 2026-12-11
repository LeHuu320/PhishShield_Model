"""Full-dataset feature parity audit for URL-derived and title-derived features.

Run from repository root:
    python backend/scripts/audit_feature_parity.py

This script does not fetch websites and does not train a model. It compares
current Backend formulas against the stored URL/Title and numeric columns in
PhiUSIIL_Extended_WHOIS_DNS.csv. CharContinuationRate is reported as
unimplemented by the current extractor and is not scored.
"""
from __future__ import annotations

import sys
from pathlib import Path
from urllib.parse import urlsplit

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend" / "app" / "services"))
from url_feature_extractor import URL_FEATURE_COLUMNS, extract_url_features  # noqa: E402
from html_dom_feature_extractor import _match_score  # noqa: E402

INPUT_FILE = ROOT / "PhiUSIIL_Extended_WHOIS_DNS.csv"
OUTPUT_DIR = ROOT / "PhishShield_Week4_Model_Training_V2_Results" / "feature_parity"
CHUNK_SIZE = 5000
TOLERANCE = 1e-8
MAX_EXAMPLES = 10

URL_FEATURES_TO_CHECK = [
    name for name in URL_FEATURE_COLUMNS if name != "CharContinuationRate"
]
TITLE_FEATURES_TO_CHECK = ["DomainTitleMatchScore", "URLTitleMatchScore"]
ALL_CHECKS = URL_FEATURES_TO_CHECK + TITLE_FEATURES_TO_CHECK


def current_title_features(url: str, title: str) -> dict[str, float]:
    parsed = urlsplit(url if "://" in url else f"http://{url}")
    hostname = (parsed.hostname or "").lower().rstrip(".")
    path = parsed.path or ""
    domain_score = _match_score(hostname.replace(".", " "), title)
    url_text = f"{hostname} {path}"
    url_score = _match_score(url_text.replace("/", " ").replace("-", " "), title)
    return {
        "DomainTitleMatchScore": domain_score,
        "URLTitleMatchScore": url_score,
    }


def main():
    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"Missing {INPUT_FILE}. Run from a checkout containing the extended CSV."
        )
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    counts = {
        name: {"rows": 0, "matched": 0, "mismatched": 0, "examples": []}
        for name in ALL_CHECKS
    }
    total_rows = 0
    invalid_urls = 0

    for chunk in pd.read_csv(INPUT_FILE, low_memory=False, chunksize=CHUNK_SIZE):
        required = {"URL", "Title"} | set(ALL_CHECKS)
        missing = sorted(required - set(chunk.columns))
        if missing:
            raise ValueError(f"CSV missing columns: {missing}")

        for record in chunk.to_dict(orient="records"):
            total_rows += 1
            url = str(record["URL"]).strip()
            title_value = record.get("Title")
            title = "" if pd.isna(title_value) else str(title_value)

            try:
                url_values = extract_url_features(url)
                title_values = current_title_features(url, title)
            except Exception as exc:
                invalid_urls += 1
                for name in ALL_CHECKS:
                    counts[name]["rows"] += 1
                    counts[name]["mismatched"] += 1
                    if len(counts[name]["examples"]) < MAX_EXAMPLES:
                        counts[name]["examples"].append({
                            "URL": url,
                            "expected": record.get(name),
                            "backend_value": None,
                            "error": str(exc),
                        })
                continue

            predicted = {**url_values, **title_values}
            for name in ALL_CHECKS:
                expected = pd.to_numeric(pd.Series([record.get(name)]), errors="coerce").iloc[0]
                actual = predicted.get(name)
                counts[name]["rows"] += 1
                matched = (
                    pd.notna(expected)
                    and actual is not None
                    and np.isfinite(float(actual))
                    and abs(float(expected) - float(actual)) <= TOLERANCE
                )
                if matched:
                    counts[name]["matched"] += 1
                else:
                    counts[name]["mismatched"] += 1
                    if len(counts[name]["examples"]) < MAX_EXAMPLES:
                        counts[name]["examples"].append({
                            "URL": url,
                            "Title": title[:180],
                            "expected": None if pd.isna(expected) else float(expected),
                            "backend_value": actual,
                        })

    summary_rows = []
    example_rows = []
    for name, item in counts.items():
        rows = item["rows"]
        summary_rows.append({
            "Feature": name,
            "Rows": rows,
            "Exact_Matches": item["matched"],
            "Mismatches": item["mismatched"],
            "Exact_Match_Rate": item["matched"] / rows if rows else np.nan,
        })
        for example in item["examples"]:
            example_rows.append({"Feature": name, **example})

    summary = pd.DataFrame(summary_rows).sort_values("Exact_Match_Rate")
    summary.to_csv(OUTPUT_DIR / "feature_parity_summary.csv", index=False)
    pd.DataFrame(example_rows).to_csv(
        OUTPUT_DIR / "feature_parity_mismatch_examples.csv", index=False
    )
    metadata = {
        "dataset": INPUT_FILE.name,
        "rows_scanned": total_rows,
        "invalid_url_rows": invalid_urls,
        "chunk_size": CHUNK_SIZE,
        "tolerance": TOLERANCE,
        "char_continuation_rate": "not_scored: current Backend returns None",
        "html_dom_scope": (
            "Only DomainTitleMatchScore and URLTitleMatchScore are checked "
            "because CSV contains Title but no original HTML snapshots."
        ),
        "note": "No website fetch, no model training, no Test-set model evaluation.",
    }
    (OUTPUT_DIR / "feature_parity_metadata.json").write_text(
        pd.Series(metadata).to_json(force_ascii=False, indent=2), encoding="utf-8"
    )
    print(summary.to_string(index=False))
    print(f"Saved parity report to: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
