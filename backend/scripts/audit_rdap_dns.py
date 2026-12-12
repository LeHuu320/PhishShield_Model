"""Kiểm định ngoại tuyến 19 cột RDAP/DNS, không thực thi notebook."""
import ast
import hashlib
import json
from pathlib import Path
from urllib.parse import urlsplit

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "PhiUSIIL_Extended_WHOIS_DNS.csv"
OUTPUT = ROOT / "results/audit"
FLAGS = ["RDAPSuccess", "DNSSuccess", "HasRegistrar", "HasDNSSEC",
         "HasMXRecord", "HasTXTRecord", "HasCNAME"]
COUNTS = ["NumberOfIPv4", "NumberOfIPv6", "DNSNameServerCount",
          "MXRecordCount", "TXTRecordCount", "CNAMERecordCount"]


def literal(code, name):
    for node in ast.parse(code).body:
        if isinstance(node, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise ValueError(name)


def schema():
    notebook = json.loads((ROOT / "TrichXuatDacTrung_WHOIS_DNS.ipynb").read_text(encoding="utf8"))
    cell = next("".join(c["source"]) for c in notebook["cells"]
                if c["cell_type"] == "code" and "RESULT_COLUMNS = [" in "".join(c["source"]))
    names = literal(cell, "RESULT_COLUMNS")[1:]
    backend = ROOT / "backend/app/services/phishshield_feature_extractor.py"
    if len(names) != 19 or len(set(names)) != 19 or names != literal(backend.read_text(encoding="utf8"), "RDAP_DNS_FEATURE_COLUMNS"):
        raise ValueError("Schema RDAP/DNS khác nhau")
    return names


def host(url):
    try:
        return (urlsplit(url if "://" in url else "http://" + url).hostname or "").rstrip(".")
    except ValueError:
        return ""


def checks(d):
    has_records = d[COUNTS].gt(0).any(axis=1)
    ok = d.DNSSuccess.eq(1)
    rdap = d.RDAPSuccess.eq(1)
    return {
        "rows": len(d), "domains": d.Domain.nunique(),
        "host_differs": int(d.Domain.ne(d.host).sum()),
        "rdap_success": int(rdap.sum()), "dns_success": int(ok.sum()),
        "both_success": int((rdap & ok).sum()), "both_failed": int((~rdap & ~ok).sum()),
        "dns_ok_no_records": int((ok & ~has_records).sum()),
        "dns_failed_with_records": int((~ok & has_records).sum()),
        "ttl_presence_mismatch": int((has_records != d.AverageTTL.notna()).sum()),
        "rdap_ok_missing_age": int((rdap & d.DomainAgeDays.isna()).sum()),
        "rdap_failed_with_age": int((~rdap & d.DomainAgeDays.notna()).sum()),
        "negative_update_age": int(d.DomainUpdatedAgeDays.lt(0).sum()),
        "negative_expiration": int(d.DomainExpirationDays.lt(0).sum()),
        "expiration_over_100_years": int(d.DomainExpirationDays.gt(36525).sum()),
        **{kind + "_mismatch": int(d["Has" + kind].ne(d[count].gt(0)).sum())
           for kind, count in [("MXRecord", "MXRecordCount"), ("TXTRecord", "TXTRecordCount"),
                               ("CNAME", "CNAMERecordCount")]},
    }


def audit(source=SOURCE, output=OUTPUT):
    names = schema()
    d = pd.read_csv(source, usecols=["URL", "Domain", "label", *names],
                    keep_default_na=False, dtype=str, skip_blank_lines=False)
    if list(d.columns[-19:]) != names or set(d.label) != {"0", "1"}:
        raise ValueError("Sai thứ tự cột hoặc nhãn")
    for name in names:
        x = pd.to_numeric(d[name].mask(d[name].eq("")), errors="raise")
        if np.isinf(x).any() or (name in FLAGS and not x.isin([0, 1]).all()):
            raise ValueError(name)
        if name not in names[:3] + ["AverageTTL"] and (x.isna() | (x < 0) | (x % 1 != 0)).any():
            raise ValueError(name)
        d[name] = x
    d["Domain"] = d.Domain.str.strip().str.lower().str.rstrip(".")
    if d.Domain.eq("").any():
        raise ValueError("Thiếu Domain")
    d["host"] = d.URL.str.strip().map(host)
    distinct = d.drop_duplicates(["Domain", *names])
    if distinct.Domain.duplicated().any():
        raise ValueError("Một Domain có nhiều vector RDAP/DNS")
    quality, missing, summary = [], [], []
    for group, part in [("all", d), *d.groupby("label")]:
        for unit, frame in [("row", part), ("domain", part.drop_duplicates("Domain"))]:
            summary.append(dict(group=group, unit=unit, **checks(frame)))
        for name in names:
            x = part[name].dropna()
            quality.append(dict(group=group, feature=name, observed=len(x), zeros=int(x.eq(0).sum()),
                                minimum=x.min(), median=x.median(), mean=x.mean(),
                                p95=x.quantile(.95), maximum=x.max()))
            flag = "RDAPSuccess" if name in names[:8] else "DNSSuccess"
            for status, subset in [("all", part), *part.groupby(flag)]:
                empty = subset[name].isna()
                missing.append(dict(group=group, feature=name, flag=flag, status=status,
                                    rows=len(subset), missing=int(empty.sum()), rate=empty.mean()))
    output.mkdir(parents=True, exist_ok=True)
    for key, rows in [("quality", quality), ("missing_analysis", missing), ("checks", summary)]:
        pd.DataFrame(rows).to_csv(output / f"rdap_dns_{key}.csv", index=False, float_format="%.10g")
    meta = dict(sha256=hashlib.sha256(source.read_bytes()).hexdigest(), features=names,
                domains_both_labels=int(d.drop_duplicates(["Domain", "label"]).Domain.duplicated().sum()))
    (output / "rdap_dns_metadata.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    audit()
