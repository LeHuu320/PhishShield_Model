"""Task 12. Xuất quan sát V3 và kiểm tra riêng các cột lịch sử trên Train V2."""
import csv
import json
from pathlib import Path
import sys
import argparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app.services.rdap_dns_v3 import CANDIDATES, COLUMNS, RECORDS, extract_rdap_dns_v3

FIXTURES = ROOT / "tests/fixtures/rdap_dns_v3.jsonl"
OUT = ROOT / "results/rdap_dns_v3"


def export(source, output):
    output.mkdir(exist_ok=True, parents=True)
    seen = set()
    with source.open(encoding="utf-8") as rows, \
         (output / "observations.csv").open("w", encoding="utf-8", newline="") as full, \
         (output / "candidates.csv").open("w", encoding="utf-8", newline="") as reduced:
        audit = csv.DictWriter(full, ["case", "utc", "rdap_status", *RECORDS, *COLUMNS], lineterminator="\n")
        model = csv.DictWriter(reduced, ["case", *CANDIDATES], lineterminator="\n")
        audit.writeheader()
        model.writeheader()
        for line in rows:
            data = json.loads(line)
            key = data.pop("case")
            if not isinstance(key, str) or not key.strip() or key in seen:
                raise ValueError("Mã bản ghi trống hoặc trùng")
            seen.add(key)
            obs = extract_rdap_dns_v3(**data)
            audit.writerow(dict(case=key, utc=obs.utc, rdap_status=obs.rdap_status,
                                **obs.dns_status, **obs.features))
            model.writerow(dict(case=key, **{k: obs.features[k] for k in CANDIDATES}))


def audit_train(output):
    import pandas as pd
    from analysis.ablation_study import data
    train, _ = data()
    rows = []
    counts = [key for key, _ in RECORDS.values()]
    for label, part in train.groupby("label"):
        rows.append(dict(label=label, rows=len(part), rdap_failed=part.RDAPSuccess.eq(0).sum(),
                         dns_failed=part.DNSSuccess.eq(0).sum(),
                         dns_failed_all_zero=(part.DNSSuccess.eq(0) & part[counts].eq(0).all(axis=1)).sum(),
                         dns_ok_all_zero=(part.DNSSuccess.eq(1) & part[counts].eq(0).all(axis=1)).sum(),
                         updated_negative=part.DomainUpdatedAgeDays.lt(0).sum(),
                         expired=part.DomainExpirationDays.lt(0).sum(),
                         **{flag + "_mismatch": part[flag].ne(part[col].gt(0)).sum()
                            for col, flag in RECORDS.values() if flag}))
    pd.DataFrame(rows).to_csv(output / "train_v2.csv", index=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.source and not args.output:
        parser.error("Chọn --output cho dữ liệu riêng")
    destination = args.output or OUT
    export(args.source or FIXTURES, destination)
    if not args.source:
        audit_train(destination)
