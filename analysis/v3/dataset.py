"""Task 15. Tái tạo tập URL lịch sử, không xuất URL thô."""
import hashlib
import json
from pathlib import Path
from urllib.parse import urlsplit
import ipaddress

import pandas as pd
import tldextract

from backend.app.services.url_features_v3 import COLUMNS, extract_url_features_v3
from backend.app.services.feature_pipeline_v3 import DIGEST

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results/v3"
V2 = ROOT / "PhishShield_Week4_Model_Training_V2_Results"
PSL = tldextract.TLDExtract(suffix_list_urls=(), cache_dir=None, include_psl_private_domains=False)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def save(name, obj):
    (OUT / name).write_text(json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False) + "\n")


def group(url):
    host = urlsplit(url if "://" in url else "http://" + url).hostname
    if not host:
        raise ValueError("Thiếu hostname")
    host = host.rstrip(".").lower()
    try:
        return str(ipaddress.ip_address(host))
    except ValueError:
        host = host.encode("idna").decode("ascii")
        return PSL(host).top_domain_under_registry_suffix or host


def deduplicate(frame):
    if not frame.label.isin([0, 1]).all() or frame.URL.isna().any():
        raise ValueError("Sai nhãn hoặc URL trống")
    conflict = frame.groupby("URL").label.transform("nunique").gt(1)
    return frame.loc[~conflict].sort_index().drop_duplicates("URL"), int(conflict.sum())


def source():
    path = ROOT / "PhiUSIIL_Extended_WHOIS_DNS.csv"
    audit = json.loads((ROOT / "results/audit/data_leakage_report.json").read_text())
    digest = hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")).hexdigest()
    if digest != audit["dataset_sha256_crlf"] or sha(V2 / "split_manifest_v2.csv") != audit["manifest_sha256"]:
        raise ValueError("Sai mã băm dữ liệu lịch sử")
    return pd.read_csv(path, usecols=["URL", "label"]), digest


def build():
    OUT.mkdir(exist_ok=True, parents=True)
    original, digest = source()
    rows, conflict = deduplicate(original)
    x = pd.DataFrame.from_records((extract_url_features_v3(url) for url in rows.URL),
                                  columns=COLUMNS, index=rows.index)
    if x.isna().any().any():
        raise ValueError("Thiếu cột URL")
    data = x.join(rows.label)
    path = OUT / "url.csv.gz"
    data.to_csv(path, index_label="row_index", compression=dict(method="gzip", mtime=0))
    save("dataset.json", dict(source_sha256_crlf=digest, schema=DIGEST, input_rows=len(original),
         conflict_rows=conflict, duplicates=len(original)-conflict-len(rows), kept=len(rows),
         label_counts=rows.label.value_counts().to_dict(), sha256=sha(path),
         feature_columns=list(COLUMNS), source="PhiUSIIL", historical=True))


if __name__ == "__main__":
    build()
