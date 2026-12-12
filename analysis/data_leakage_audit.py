"""Offline V2 split audit. Only training rows are used for feature diagnostics."""
import hashlib
import json
import sys
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd
import tldextract
from matplotlib.figure import Figure

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.scripts.audit_rdap_dns import host
from backend.app.services.phishshield_feature_extractor import ALL_FEATURE_COLUMNS as FEATURES

V2 = ROOT / "PhishShield_Week4_Model_Training_V2_Results"
OUT = ROOT / "results/audit"
SPLITS = ["train", "validation", "test"]


def align(manifest, n, sizes):
    ids = manifest.row_index
    if not pd.api.types.is_integer_dtype(ids) or sorted(ids) != list(range(n)):
        raise ValueError("Manifest phải có đúng một dòng cho mỗi chỉ số CSV")
    if manifest.split.value_counts().to_dict() != sizes or set(sizes) != set(SPLITS):
        raise ValueError("Sai kích thước tập V2")
    return manifest.set_index("row_index").split.reindex(range(n))


def overlap(key, split):
    counts = pd.DataFrame({"key": key, "split": split}).groupby(["key", "split"]).size().unstack(fill_value=0).reindex(columns=SPLITS, fill_value=0)
    result = {}
    for a, b in combinations(SPLITS, 2):
        common = counts[(counts[a] > 0) & (counts[b] > 0)]
        result[a + "_" + b] = dict(keys=len(common), left_rows=int(common[a].sum()),
                                   right_rows=int(common[b].sum()))
    return result


def separation(x, y):
    """AUC in the stronger direction, tie weight 0.5, observed pairs only."""
    ranks = x.rank()
    positives = ranks[y.eq(1)].dropna()
    n = len(positives)
    m = ranks.count() - n
    if not n or not m:
        return np.nan
    auc = (positives.sum() - n * (n + 1) / 2) / (n * m)
    return max(auc, 1 - auc)


def diagnostics(x, y, output):
    records = []
    for name, col in x.items():
        missing = col.isna()
        records.append(dict(feature=name, observed=col.count(), auc=separation(col, y),
                            missing_phishing=missing[y.eq(0)].mean(),
                            missing_legitimate=missing[y.eq(1)].mean(),
                            missing_auc=separation(missing, y)))
    pd.DataFrame(records).sort_values("auc", ascending=False).to_csv(
        output / "train_feature_separation.csv", index=False, float_format="%.8f")
    corr = x.corr(method="spearman")
    corr.to_csv(output / "train_spearman.csv", float_format="%.8f")
    pairs = []
    for a, b in combinations(x.columns, 2):
        rho = corr.loc[a, b]
        if abs(rho) >= .9:
            pairs.append(dict(first=a, second=b, rho=rho,
                              complete=int((x[a].notna() & x[b].notna()).sum()),
                              identical=bool(x[a].eq(x[b]).fillna(False).all())))
    pairs.sort(key=lambda p: -abs(p["rho"]))
    pd.DataFrame(pairs, columns=["first", "second", "rho", "complete", "identical"]).to_csv(
        output / "train_redundancy.csv", index=False, float_format="%.8f")
    fig = Figure(figsize=(10, 5.8), layout="constrained")
    ax = fig.subplots()
    top = pairs[:12][::-1]
    bars = ax.barh([p["first"] + "  /  " + p["second"] for p in top],
                   [abs(p["rho"]) for p in top], color="#07766B")
    ax.bar_label(bars, labels=[f'{p["rho"]:+.8f}' for p in top], padding=4)
    ax.set_xlim(0, 1.3)
    ax.set_xticks(np.arange(0, 1.01, .2))
    ax.set_title("Các cặp đặc trưng tương quan cao trên Train V2", loc="left", pad=14)
    ax.set_xlabel("Độ dài thanh biểu thị |ρ| Spearman, nhãn ghi hệ số có dấu")
    fig.savefig(output / "feature_correlation.png", dpi=130)


def run(output=OUT):
    meta = json.loads((V2 / "dataset_split_metadata_v2.json").read_text(encoding="utf8"))
    source = ROOT / meta["input_file"]
    raw = source.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(raw.replace(b"\n", b"\r\n")).hexdigest() != meta["dataset_sha256"]:
        raise ValueError("CSV không khớp SHA-256 V2")
    del raw
    manifest = V2 / "split_manifest_v2.csv"
    d = pd.read_csv(source, usecols=["URL", "Domain", "label", *FEATURES],
                    keep_default_na=False, na_values={name: [""] for name in FEATURES})
    split = align(pd.read_csv(manifest), len(d), meta["split_rows"])
    if set(d.label) != {0, 1} or not all(pd.api.types.is_numeric_dtype(d[k]) for k in FEATURES):
        raise ValueError("Sai kiểu dữ liệu V2")
    output.mkdir(parents=True, exist_ok=True)
    domain = d.Domain.str.strip().str.lower().str.rstrip(".")
    h = d.URL.str.strip().map(host)
    if h.eq("").any() or domain.eq("").any():
        raise ValueError("Cần xử lý riêng khóa rỗng")
    dup = d.URL.duplicated(keep=False)
    mixed = d.groupby(domain).label.nunique().gt(1)
    both = domain.isin(mixed[mixed].index)
    different = h.ne(domain)
    cases = pd.DataFrame(dict(record_1based=d.index + 1, split=split, label=d.label,
                              domain_group=pd.factorize(domain)[0], mixed_domain=both,
                              duplicate_url=dup, host_difference=np.select(
                                  [~different, domain.str.contains("@"), domain.str.contains(r":\d+$")],
                                  ["none", "userinfo", "port"], default="other")))
    cases[both | different | dup].to_csv(output / "leakage_cases.csv", index=False)
    report = dict(rows=len(d), manifest_sha256=hashlib.sha256(manifest.read_bytes()).hexdigest(),
                  dataset_sha256_crlf=meta["dataset_sha256"], tldextract=tldextract.__version__,
                  unique_urls=d.URL.nunique(), duplicate_groups=d.URL[dup].nunique(),
                  duplicate_rows=int(dup.sum()), duplicate_labels=d.label[dup].value_counts().to_dict(),
                  conflicting_urls=int(d.groupby("URL").label.nunique().gt(1).sum()),
                  mixed_domains=int(mixed.sum()), mixed_rows=d.label[both].value_counts().to_dict(),
                  hostname_mismatch=cases.host_difference[different].value_counts().to_dict(),
                  overlaps={}, fallback_hosts={})
    keys = {"URL": d.URL, "Domain": domain, "hostname": h,
            "vector66": d.groupby(FEATURES, dropna=False, sort=False).ngroup()}
    for private in [False, True]:
        psl = tldextract.TLDExtract(suffix_list_urls=(), include_psl_private_domains=private,
                                    cache_dir=None)
        name = "private_psl" if private else "public_psl"
        roots = {k: psl(k).top_domain_under_registry_suffix for k in h.unique()}
        report["fallback_hosts"][name] = sum(not v for v in roots.values())
        keys[name] = h.map({k: v or k for k, v in roots.items()})
    for name, key in keys.items():
        report["overlaps"][name] = overlap(key, split)
    train = split.eq("train")
    test = split.eq("test")
    report["test_shared_with_train"] = {}
    for name in ("public_psl", "private_psl", "vector66"):
        key = keys[name]
        seen = key[test].isin(key[train])
        report["test_shared_with_train"][name] = {
            str(label): int(values.sum()) for label, values in seen.groupby(d.label[test])
        }
    diagnostics(d.loc[train, FEATURES], d.label[train], output)
    (output / "data_leakage_report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    run()
