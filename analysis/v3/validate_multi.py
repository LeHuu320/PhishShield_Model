"""Đo định tuyến trên tập lịch sử và phát lại quan sát JSONL ngoại tuyến."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd
from backend.app.services.calibration_v3 import calibrated
from backend.app.services.model_loader import load_v3
from backend.app.services.profile_v3 import extract
from backend.app.services.feature_pipeline_v3 import from_snapshot
from backend.app.services.prediction_v3 import predict_row, verdict
from backend.app.services.multisource_v3 import NET
from backend.app.services.url_features_v3 import extract_url_features_v3
from .dataset import ROOT, group, source
from .multi import historical, write
from .train import metrics


def score(frame, role):
    bundle = load_v3(role)
    pred = bundle["pipeline"].predict_proba(frame[bundle["feature_columns"]])[:, 0]
    p = calibrated(pred, bundle["calibration"])
    high, low = bundle["threshold"], bundle["review_threshold"]
    return np.array([verdict(v, low, high) for v in p]), p


def summarize(labels, actions):
    result = {}
    for label, key in [(0, "phishing"), (1, "legitimate")]:
        result[key] = {a: int(((actions == a) & (labels == label)).sum())
                       for a in ("alert","review","below","unavailable")}
    if len(set(labels)) == 2:
        # Đánh giá cảnh báo trực tiếp, không tính review là phát hiện đúng.
        m = metrics(labels, (actions == "alert").astype(float), .5)
        result.update({k: m[k] for k in ("accuracy","recall","precision","f1","fpr")})
    return result


def evaluate(out):
    with TemporaryDirectory() as tmp:
        data = historical(Path(tmp), include_unavailable=True)
    test = data.loc[data.split.eq("test")]
    urls = source()[0].loc[test.index, "URL"]
    action, _ = score(pd.DataFrame([extract(u) for u in urls]), "url")
    labels = test.label.to_numpy()
    report = {"url_only": summarize(labels, action)}
    mask = test.eligible.to_numpy()
    for role in ("network", "main"):
        combined = action.copy()
        chosen, p = score(test.loc[mask], role)
        reference = json.loads((out/"metrics.json").read_text())[role]["test"]
        measured = metrics(labels[mask], p, load_v3(role)["threshold"])
        if any(not np.isclose(measured[k], reference[k]) for k in measured):
            raise ValueError("Không khớp phép đo sau đóng gói")
        combined[mask] = chosen
        report[role + "_then_url"] = summarize(labels, combined)
    # Đo bổ sung sau khi xem độ phủ, không điều chỉnh lại ngưỡng.
    combined = action.copy()
    combined[mask] = score(test.loc[mask], "main")[0]
    combined[~mask] = score(test.loc[~mask], "page")[0]
    report["main_then_page_exploratory"] = summarize(labels, combined)
    write(out/"routing.json", report)

    cases = pd.read_csv(ROOT/"tests/regression/legitimate_websites.csv").set_index("case")
    rows = []
    for kind in ("snapshot", "backend"):
        frame = pd.read_csv(ROOT/f"results/regression/{kind}_vectors.csv").set_index("case")
        for case, r in frame.iterrows():
            values = r.to_dict() | extract_url_features_v3(cases.loc[case,"url"])
            if not r.DNSSuccess:
                values.update(dict.fromkeys(NET[7:],np.nan))
            if not r.RDAPSuccess:
                values.update(dict.fromkeys(NET[:7],np.nan))
            role = ("main" if kind == "snapshot" else "network") if pd.notna(values["DomainAgeDays"]) else (
                "page" if kind == "snapshot" else "url")
            if role == "url":
                values = extract(cases.loc[case,"url"])
            act, p = score(pd.DataFrame([values]), role)
            rows.append(dict(case=case, source=kind, role=role, verdict=act[0], score=p[0]))
    pd.DataFrame(rows).to_csv(out/"replay.csv", index=False)


def external(path, out):
    excluded = set(source()[0].URL.map(group))
    seen, rows = set(), []
    with path.open(encoding="utf8") as stream:
        for line in stream:
            record = json.loads(line)
            label = record.pop("label")
            if label not in (0, 1) or not record.pop("evidence", "").strip():
                raise ValueError("Cần nhãn và căn cứ xác nhận")
            domain = group(record["url"])
            if domain in excluded or domain in seen:
                raise ValueError("Trùng miền với PhiUSIIL hoặc trong tập ngoài")
            seen.add(domain)
            result = predict_row(from_snapshot(**record))
            rows.append((label, result["configuration"] or "unavailable", result["verdict"]))
    df = pd.DataFrame(rows, columns=["label","role","action"])
    if set(df.label) != {0,1}:
        raise ValueError("Thiếu một trong hai lớp")
    write(out/"observations.json", {k:summarize(part.label, part.action)
          for k, part in [("all",df), *df.groupby("role")]})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--observations", type=Path)
    args = parser.parse_args()
    out = ROOT / "results/v32"
    if args.observations:
        external(args.observations, out)
    else:
        evaluate(out)
