"""Kiểm định HTML/DOM ngoại tuyến. Chạy python backend/scripts/audit_html_features.py."""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib.figure import Figure

sys.path.insert(0, str(Path(__file__).resolve().parent))
from audit_feature_parity import (INPUT_FILE, OUTPUT_DIR, TITLE_FEATURES_TO_CHECK,
                                  TOLERANCE, current_title_features)
from html_dom_feature_extractor import HTML_FEATURE_COLUMNS as FEATURES

REFS = ["NoOfExternalRef", "NoOfSelfRef", "NoOfEmptyRef"]
GROUPS = {0: "Phishing", 1: "Hợp pháp"}


def validate(data):
    if not data.label.isin([0, 1]).all() or data.empty:
        raise ValueError("Cần dữ liệu có nhãn 0 hoặc 1")
    for name in FEATURES:
        values = pd.to_numeric(data[name].replace("", np.nan), errors="raise")
        valid = values.dropna()
        if not np.isfinite(valid).all() or (valid < 0).any():
            raise ValueError(f"Giá trị không hợp lệ tại {name}")
        data[name] = values


def status(name):
    if name in TITLE_FEATURES_TO_CHECK:
        return "heuristic", "URL + Title"
    if name == "HasTitle":
        return "approximate", "Title"
    if name in ("NoOfURLRedirect", "NoOfSelfRedirect"):
        return "unavailable", "HTTP history"
    if name == "Robots":
        return "unavailable", "HTML + robots.txt"
    return "unavailable", "HTML snapshot"


def summarize(data, group):
    for name in FEATURES:
        x = data[name].dropna()
        state, evidence = status(name)
        yield dict(feature=name, group=group, rows=len(data), missing=len(data)-len(x),
                   distinct=x.nunique(), minimum=x.min(), median=x.median(), mean=x.mean(),
                   p95=x.quantile(.95), maximum=x.max(), zeros=int(x.eq(0).sum()),
                   positive_rate=x.gt(0).mean(), status=state, evidence=evidence)


def compare_titles(data):
    scores = []
    for url, title in zip(data.URL, data.Title):
        try:
            scores.append(current_title_features(url.strip(), title.strip()) if url.strip() else {})
        except ValueError:
            scores.append({})
    return pd.DataFrame(scores, columns=TITLE_FEATURES_TO_CHECK, index=data.index)


def title_metrics(data, scores, group):
    for name in TITLE_FEATURES_TO_CHECK:
        for scale in (1, 100):
            diff = (data[name] - scores[name] * scale).abs().dropna()
            positive = diff[data.loc[diff.index, name] > 0]
            yield dict(feature=name, group=group, scale=scale, compared=len(diff),
                       matches=int((diff <= TOLERANCE).sum()), match_rate=(diff <= TOLERANCE).mean(),
                       mae=diff.mean(), positive_rows=len(positive),
                       positive_match_rate=(positive <= TOLERANCE).mean())


def plot(stats, output):
    fig = Figure(figsize=(10, 11), layout="constrained")
    ax = fig.subplots()
    y = np.arange(len(FEATURES))
    for label, color, shift in [(0, "#B94724", -.17), (1, "#00736B", .17)]:
        values = stats[stats.group == str(label)].set_index("feature").loc[FEATURES]
        bars = ax.barh(y + shift, values.positive_rate * 100, height=.32,
                       label=GROUPS[label], color=color)
        ax.bar_label(bars, fmt="%.1f", fontsize=8, padding=3)
    ax.set_yticks(y, FEATURES)
    ax.invert_yaxis()
    ax.set_xlim(0, 112)
    ax.set_xticks(range(0, 101, 20))
    ax.set_axisbelow(True)
    ax.grid(axis="x", alpha=.22)
    ax.set_title("Tỷ lệ giá trị lớn hơn 0 theo nhãn (%)", loc="left", fontsize=15, pad=15)
    ax.legend(loc="lower right", bbox_to_anchor=(1, 1), ncol=2, frameon=False)
    ax.set_xlabel("PhiUSIIL mở rộng   •   Mẫu số là số bản ghi có giá trị trong từng lớp")
    fig.savefig(output / "html_feature_distribution.png", dpi=145)


def audit(source=INPUT_FILE, output=OUTPUT_DIR):
    data = pd.read_csv(source, usecols=["URL", "Title", "label", *FEATURES],
                       keep_default_na=False, dtype={"URL": str, "Title": str, "label": int},
                       skip_blank_lines=False)
    validate(data)
    scores = compare_titles(data)
    stats, titles, patterns, bins = [], [], [], []
    for key, part in [("all", data), *data.groupby("label")]:
        group = str(key)
        stats.extend(summarize(part, group))
        titles.extend(title_metrics(part, scores.loc[part.index], group))
        refs = part[REFS].dropna()
        for flags, count in refs.gt(0).value_counts().sort_index().items():
            patterns.append(dict(group=group, **dict(zip(REFS, flags)), count=count,
                                 rate=count / len(refs)))
        for name in REFS:
            x = part[name].dropna()
            counts = pd.cut(x, [-1, 0, 5, 20, 100, np.inf],
                            labels=["0", "1–5", "6–20", "21–100", ">100"]).value_counts(sort=False)
            for bucket, count in counts.items():
                bins.append(dict(group=group, feature=name, bucket=bucket, count=count,
                                 rate=count / len(x) if len(x) else np.nan))
    output.mkdir(parents=True, exist_ok=True)
    stats = pd.DataFrame(stats)
    for filename, rows in [("feature_statistics", stats), ("title_comparison", titles),
                           ("reference_patterns", patterns), ("reference_bins", bins)]:
        pd.DataFrame(rows).to_csv(output / f"html_{filename}.csv", index=False, float_format="%.10g")
    zero_title = data.Title.str.strip().eq("0")
    meta = dict(rows=len(data), sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                tolerance=TOLERANCE, title_zero=int(zero_title.sum()),
                title_zero_with_flag=int((zero_title & data.HasTitle.eq(1)).sum()),
                title_nonzero_without_flag=int((~zero_title & data.HasTitle.eq(0)).sum()),
                self_redirect_gt_total=int((data.NoOfSelfRedirect > data.NoOfURLRedirect).sum()))
    (output / "html_metadata.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf8")
    plot(stats, output)


if __name__ == "__main__":
    audit()
