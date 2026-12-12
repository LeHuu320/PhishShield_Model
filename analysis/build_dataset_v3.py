"""Tạo ma trận 56 cột từ từng quan sát đồng bộ, không ghép qua hostname."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app.services.feature_pipeline_v3 import COLUMNS, DIGEST, FIELDS, GROUPS, VERSION, from_snapshot, validate

FIXTURE = ROOT / "tests/fixtures/pipeline_v3.jsonl"
OUT = ROOT / "results/pipeline_v3"


def _write(source, folder):
    seen = set()
    labelled = complete = 0
    counts = dict.fromkeys(GROUPS, 0)
    with source.open(encoding="utf-8") as rows, \
         (folder / "features.csv").open("w", encoding="utf-8", newline="") as matrix, \
         (folder / "targets.csv").open("w", encoding="utf-8", newline="") as targets, \
         (folder / "quality.jsonl").open("w", encoding="utf-8") as quality:
        features = csv.writer(matrix, lineterminator="\n")
        labels = csv.writer(targets, lineterminator="\n")
        features.writerow(COLUMNS)
        labels.writerow(["row_index", "case", "label"])
        for index, line in enumerate(rows):
            try:
                sample = json.loads(line)
                if not isinstance(sample, dict):
                    raise ValueError("Cần đối tượng JSON")
                case = sample.pop("case")
                label = sample.pop("label", None)
                if not isinstance(case, str) or not case.strip() or case != case.strip() or case in seen:
                    raise ValueError("Mã bản ghi trống, có khoảng trắng biên hoặc trùng")
                if label is not None and (type(label) is not int or label not in (0, 1)):
                    raise ValueError("Nhãn phải là 0, 1 hoặc null")
                row = from_snapshot(**sample)
            except (KeyError, TypeError, ValueError, AttributeError) as exc:
                raise ValueError(f"Dòng {index + 1} không hợp lệ: {exc}") from exc
            seen.add(case)
            labelled += int(label is not None)
            complete += int(row.quality["complete"])
            for group, observed in row.quality["observed"].items():
                counts[group] += observed
            features.writerow(row.vector())
            labels.writerow([index, case, label])
            quality.write(json.dumps(dict(row_index=index, case=case, **row.quality)) + "\n")
    if not seen:
        raise ValueError("Tệp đầu vào trống")
    files = {}
    for path in sorted(folder.iterdir()):
        with path.open("rb") as stream:
            files[path.name] = hashlib.file_digest(stream, "sha256").hexdigest()
    summary = dict(version=VERSION, schema_sha256=DIGEST, rows=len(seen), labelled=labelled,
                   complete=complete, columns=len(COLUMNS), observed_cells=counts, files=files)
    (folder / "manifest.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def build(source, output):
    output.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=output) as tmp:
        staging = Path(tmp)
        summary = _write(source, staging)
        for name in [*summary["files"], "manifest.json"]:
            (staging / name).replace(output / name)
    return summary


def load_dataset(folder, *, require_labels=True):
    """Kiểm tra các tệp trước khi trả ma trận kiểu nullable và nhãn riêng."""
    import pandas as pd

    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    if manifest["version"] != VERSION or manifest["schema_sha256"] != DIGEST:
        raise ValueError("Bộ dữ liệu không khớp phiên bản hoặc schema")
    for name in ("features.csv", "targets.csv", "quality.jsonl"):
        with (folder / name).open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != manifest["files"][name]:
                raise ValueError(f"Sai mã băm {name}")
    types = {f["name"]: ("Int64" if f["dtype"] == "int64" else "float64") for f in FIELDS}
    x = pd.read_csv(folder / "features.csv", dtype=types, float_precision="round_trip")
    # Parser Float64 nullable làm tròn chữ số cuối trước khi áp dụng round_trip.
    x = x.astype({k: "Float64" for k, v in types.items() if v == "float64"})
    targets = pd.read_csv(folder / "targets.csv", dtype={"case": str, "label": "Int64"},
                          keep_default_na=False, na_values={"label": [""]})
    if tuple(x.columns) != COLUMNS or len(x) != manifest["rows"]:
        raise ValueError("Sai cấu trúc ma trận")
    if not x.index.equals(pd.Index(targets.row_index)) or not targets["case"].is_unique:
        raise ValueError("Mã bản ghi không khớp ma trận")
    if not targets.label.dropna().isin([0, 1]).all() or (require_labels and targets.label.isna().any()):
        raise ValueError("Nhãn thiếu hoặc không hợp lệ")
    for values in x.itertuples(index=False, name=None):
        validate({key: None if pd.isna(v) else v.item() for key, v in zip(COLUMNS, values)})
    return x, targets


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.source and (not args.output or args.output.resolve() == OUT.resolve()):
        parser.error("Dùng --output riêng cho dữ liệu của bạn")
    print(json.dumps(build(args.source or FIXTURE, args.output or OUT), indent=2))
