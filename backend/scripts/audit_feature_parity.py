"""Full-dataset feature parity audit for URL-derived and title-derived features.

Run from repository root:
    python backend/scripts/audit_feature_parity.py

This script does not fetch websites and does not train a model. It compares
current Backend formulas against the stored URL/Title and numeric columns in
PhiUSIIL_Extended_WHOIS_DNS.csv. CharContinuationRate is reported as
unimplemented by the current extractor and is not scored.
"""
from __future__ import annotations

import hashlib
import json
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
OUTPUT_DIR = ROOT / "results" / "audit"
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


def audit(source=INPUT_FILE, output=OUTPUT_DIR, chunksize=CHUNK_SIZE):
    features = URL_FEATURE_COLUMNS + TITLE_FEATURES_TO_CHECK
    required = ["URL", "Title", "label", *features]
    groups = ("all", "0", "1")
    stats = {(name, group): dict(rows=0, compared=0, exact=0, within=0,
                                 missing_csv=0, missing_backend=0, error_sum=0.0)
             for name in features for group in groups}
    examples = {name: [] for name in features}
    total = invalid = 0
    for chunk in pd.read_csv(source, usecols=required, chunksize=chunksize,
                             keep_default_na=False, dtype=str, skip_blank_lines=False):
        labels = pd.to_numeric(chunk.label, errors="raise")
        if not labels.isin([0, 1]).all():
            raise ValueError("Nhãn phải là 0 hoặc 1")
        predictions = []
        for url, title in zip(chunk.URL, chunk.Title):
            url = url.strip()
            try:
                if not url:
                    raise ValueError("URL trống")
                predictions.append({**extract_url_features(url),
                                    **current_title_features(url, title)})
            except (ValueError, UnicodeError):
                invalid += 1
                predictions.append({})
        frame = pd.DataFrame(predictions, columns=features)
        masks = {"all": np.ones(len(chunk), dtype=bool),
                 "0": labels.to_numpy() == 0, "1": labels.to_numpy() == 1}
        for name in features:
            expected = pd.to_numeric(chunk[name], errors="coerce").to_numpy(dtype=float)
            actual = frame[name].to_numpy(dtype=float)
            valid = np.isfinite(expected) & np.isfinite(actual)
            delta = np.abs(expected - actual)
            for group, mask in masks.items():
                item = stats[name, group]
                diff = delta[valid & mask]
                item["rows"] += int(mask.sum())
                item["compared"] += len(diff)
                item["exact"] += int((diff == 0).sum())
                item["within"] += int((diff <= TOLERANCE).sum())
                item["error_sum"] += float(diff.sum())
                item["missing_csv"] += int((mask & ~np.isfinite(expected)).sum())
                item["missing_backend"] += int((mask & ~np.isfinite(actual)).sum())
            remaining = MAX_EXAMPLES - len(examples[name])
            for i in np.flatnonzero(valid & (delta > TOLERANCE))[:remaining]:
                examples[name].append((name, total + i + 1, labels.iloc[i], expected[i], actual[i]))
        total += len(chunk)
    if not total:
        raise ValueError("CSV rỗng")
    output.mkdir(parents=True, exist_ok=True)
    rows = []
    for (name, group), item in stats.items():
        n = item["compared"]
        error = item.pop("error_sum")
        rows.append(dict(feature=name, group=group, **item,
                         mismatches=n - item["within"],
                         exact_rate=item["exact"] / n if n else None,
                         mae=error / n if n else None))
    summary = pd.DataFrame(rows)
    for filename, names in [("url", URL_FEATURE_COLUMNS), ("title", TITLE_FEATURES_TO_CHECK)]:
        summary[summary.feature.isin(names)].to_csv(output / f"{filename}_feature_parity.csv", index=False)
        pd.DataFrame([row for name in names for row in examples[name]],
                     columns=["feature", "record_1based", "label", "csv", "backend"]).to_csv(
                         output / f"{filename}_feature_mismatches.csv", index=False)
    metadata = dict(dataset=source.name, sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                    rows_scanned=total, invalid_url_rows=invalid, tolerance=TOLERANCE,
                    examples_per_feature=MAX_EXAMPLES)
    (output / "feature_parity_metadata.json").write_text(
        json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    print(summary[summary.group == "all"].to_string(index=False))


if __name__ == "__main__":
    audit()
