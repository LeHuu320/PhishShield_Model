"""Task 09. Mặc định chỉ chạy lại từ các vector đã lưu, không truy cập mạng."""
import argparse
import json
import requests
import xgboost as xgb
from scipy.special import expit
import hashlib
import sys
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

import joblib
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
from analysis.ablation_study import FULL, HTML_DOM, OUT, V2, configurations, data, make_models
from app.services import html_dom_feature_extractor as html
from app.services import phishshield_feature_extractor as extractor
from app.services.prediction_service import predict_website
from app.services.model_loader import load_model_bundle

CASES = ROOT / "tests/regression/legitimate_websites.csv"
RESULTS = ROOT / "results/regression"
CANDIDATES = {"G": "LightGBM", "E": "XGBoost", "H": "LightGBM", "C": "LightGBM", "A": "LightGBM"}


def capture():
    # Chỉ lưu vector số và siêu dữ liệu. Không lưu HTML, cookie hay phản hồi thô.
    records = []
    original = html._safe_fetch
    for row in pd.read_csv(CASES).itertuples():
        info = dict(case=row.case, utc=datetime.now(timezone.utc).isoformat(), status=0,
                    page_bytes=0, html_sha256="", error="")
        def observed(*args, **kwargs):
            try:
                response, history, final = original(*args, **kwargs)
                info.update(status=response.status_code, page_bytes=len(response.content),
                            html_sha256=hashlib.sha256(response.content).hexdigest())
                return response, history, final
            except Exception as exc:
                info["error"] = type(exc).__name__
                raise
        start = perf_counter()
        with patch.object(html, "_safe_fetch", observed):
            features = extractor.extract_all_features(row.url)
        info["seconds"] = round(perf_counter()-start, 3)
        info["html_observed"] = sum(features[k] is not None for k in HTML_DOM)
        print(row.case, info["error"], info["html_observed"], features["RDAPSuccess"],
              features["DNSSuccess"], info["seconds"], flush=True)
        records.append({**info, **features})
    return pd.DataFrame(records)


def build(folder):
    train, val = data()
    reference = pd.read_csv(OUT / "model_comparison.csv")
    folder.mkdir(exist_ok=True, parents=True)
    for code, name in CANDIDATES.items():
        indicator = code != "G"
        match = reference[(reference.config == code) & (reference.model == name)
                          & (reference.indicator == indicator) & (reference["mode"] == "selected")]
        ref = match.iloc[0]
        cols = configurations()[code]
        pipe = Pipeline([("imputer", SimpleImputer(strategy="median", add_indicator=indicator,
                                                   keep_empty_features=True)),
                         ("model", make_models()[name])])
        pipe.fit(train[cols], train.label)
        p = pipe.predict_proba(val[cols])[:, 0]
        flagged = p >= ref.threshold
        fp = int((flagged & val.label.eq(1)).sum())
        fn = int((~flagged & val.label.eq(0)).sum())
        print(code, fp, fn, "expected", ref.fp, ref.fn, flush=True)
        if (fp, fn) != (ref.fp, ref.fn):
            raise ValueError(f"{code} không khớp Validation Task 08")
        bundle = dict(configuration=code, model_name=name, pipeline=pipe, feature_columns=cols,
                      threshold=float(ref.threshold), label_mapping={0:"Phishing", 1:"Legitimate"},
                      validation_fp=fp, validation_fn=fn, research_only=True)
        joblib.dump(bundle, folder / f"{code}.joblib", compress=3)


def replay(folder, original):
    """Phát lại HTML tĩnh từ tệp cục bộ. Không gọi mạng, không chạy JS."""
    rows = []
    for page in pd.read_csv(CASES).itertuples():
        info = json.loads((folder / f"{page.case}.json").read_text())
        if info["url"] != page.url:
            raise ValueError(page.case)
        response = requests.Response()
        response.status_code = 200
        response.headers["Content-Type"] = "text/html"
        response.encoding = info["encoding"]
        response._content = (folder / f"{page.case}.html").read_bytes()
        with patch.object(html, "_safe_fetch", return_value=(response, [], page.url)), \
             patch.object(html, "_is_public_host", return_value=False), \
             patch.object(requests.sessions.Session, "request", side_effect=AssertionError("offline")):
            values = html.extract_html_dom_features(page.url)
        if any(v is None for v in values.values()):
            raise ValueError(f"Thiếu HTML {page.case}")
        row = original.set_index("case").loc[page.case, FULL].to_dict()
        row.update(values)
        rows.append(dict(case=page.case, utc=info["utc"], page_bytes=len(response.content),
                         html_sha256=hashlib.sha256(response.content).hexdigest(), **row))
    return pd.DataFrame(rows)


def variants(folder):
    cases = pd.read_csv(CASES).set_index("case")
    for source in ["backend", "snapshot"]:
        frame = pd.read_csv(folder / f"{source}_vectors.csv").set_index("case")
        if not frame.index.equals(cases.index):
            raise ValueError("Sai danh sách trường hợp")
        yield source, frame[FULL].copy()
        if source == "snapshot":
            frame = frame[FULL].copy()
            for case, url in cases.url.items():
                for key, value in extractor.extract_url_features(url.rstrip("/")).items():
                    frame.loc[case, key] = value
            yield "snapshot_no_slash", frame


def contributions(model, x):
    if isinstance(model, xgb.XGBClassifier):
        model.set_params(n_jobs=2)
        return model.get_booster().predict(xgb.DMatrix(x, nthread=2), pred_contribs=True)
    return model.booster_.predict(x, pred_contrib=True, num_threads=2)


def evaluate(folder):
    cases = pd.read_csv(CASES).set_index("case")
    bundles = {"D": load_model_bundle()}
    baseline = pd.read_csv(OUT / "baseline_check.csv")
    main = bundles["D"]
    counts = baseline[(baseline.model == main["model_name"]) &
                      (baseline.threshold == main["threshold"])].set_index("outcome").task07
    registry = []
    for code, algo in CANDIDATES.items():
        path = folder / "models" / f"{code}.joblib"
        b = joblib.load(path)
        if b["feature_columns"] != configurations()[code] or b["model_name"] != algo:
            raise ValueError(code)
        bundles[code] = b
    predictions, explanations = [], []
    for code, b in bundles.items():
        cols, pipe = b["feature_columns"], b["pipeline"]
        path = V2 / "phishshield_main_model_v2.joblib" if code == "D" else folder / "models" / f"{code}.joblib"
        if list(pipe["imputer"].feature_names_in_) != cols or list(pipe["model"].classes_) != [0,1]:
            raise ValueError("Schema/nhãn không khớp")
        registry.append(dict(code=code, algorithm=b["model_name"], columns=len(cols),
                             threshold=b["threshold"], sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                             validation_fp=counts["FP"] if code == "D" else b["validation_fp"], validation_fn=counts["FN"] if code == "D" else b["validation_fn"]))
        for scenario, frame in variants(folder):
            selected = frame[cols]
            x = pipe["imputer"].transform(selected)
            names = pipe["imputer"].get_feature_names_out(cols)
            model = pipe["model"]
            phi = contributions(model, x)
            prob = (1 - model.booster_.predict(x, num_threads=2) if hasattr(model, "booster_")
                    else model.predict_proba(x)[:, 0])
            if not np.allclose(expit(phi.sum(axis=1)), 1-prob, atol=1e-5):
                raise ValueError("Sai tổng SHAP")
            for i, case in enumerate(frame.index):
                missing = selected.iloc[i].isna()
                label = int(prob[i] < b["threshold"])
                key = dict(scenario=scenario, case=case, code=code)
                details = {}
                if code == "D":
                    result = predict_website(frame.iloc[i].to_dict())
                    if result["prediction"] != label or not np.isclose(result["phishing_probability"], prob[i]):
                        raise ValueError("Không khớp Backend")
                    details = dict(backup=result["backup_prediction"], review=result["needs_manual_review"])
                predictions.append(dict(**key, threshold=b["threshold"], p_phishing=prob[i],
                    label=label, expected=cases.loc[case,"expected"], missing=int(missing.sum()),
                    html_missing=int(missing.reindex(HTML_DOM, fill_value=False).sum()), **details))
                for rank, j in enumerate(np.argsort(-np.abs(phi[i,:-1]))[:8], 1):
                    explanations.append(dict(**key, rank=rank, feature=names[j], input_used=x[i,j],
                        imputed=bool(missing.get(names[j], False)), shap_legitimate=phi[i,j]))
    for filename, records in [("models", registry), ("predictions", predictions), ("shap_top8", explanations)]:
        pd.DataFrame(records).to_csv(folder / f"{filename}.csv", index=False, float_format="%.10g")


def profile(folder):
    """Đối chiếu biểu diễn URL và độ dài dòng HTML với riêng Train V2."""
    df = pd.read_csv(ROOT / "PhiUSIIL_Extended_WHOIS_DNS.csv",
                     usecols=["URL", "label", "NoOfSubDomain", "LargestLineLength"])
    splits = pd.read_csv(V2 / "split_manifest_v2.csv").set_index("row_index").split.sort_index()
    rows = []
    for label, part in df[splits.eq("train")].groupby("label"):
        rows.append(dict(label=label, rows=len(part),
                         www=int(part.URL.str.match(r"(?i)^https?://www\.").sum()),
                         trailing_slash=int(part.URL.str.endswith("/").sum()),
                         zero_subdomains=int(part.NoOfSubDomain.eq(0).sum()),
                         largest_line_p99=part.LargestLineLength.quantile(.99)))
    pd.DataFrame(rows).to_csv(folder / "train_profile.csv", index=False)


def plot(folder):
    from matplotlib.figure import Figure
    from matplotlib.colors import ListedColormap
    cases = pd.read_csv(CASES).set_index("case")
    results = pd.read_csv(folder / "predictions.csv")
    fig = Figure(figsize=(11, 5), layout="constrained")
    axes = fig.subplots(1, 2, sharey=True)
    for ax, scenario, title in zip(axes, ["snapshot", "snapshot_no_slash"],
                                    ["Có dấu / ở cuối", "Bỏ dấu / ở cuối"]):
        frame = results[results.scenario == scenario].pivot(index="case", columns="code", values="label")
        frame = frame.loc[cases.index, ["D", *CANDIDATES]]
        ax.imshow(frame, cmap=ListedColormap(["#AE3C23", "#076856"]), vmin=0, vmax=1, aspect="auto")
        for i, row in enumerate(frame.values):
            for j, label in enumerate(row):
                ax.text(j, i, "Đúng" if label == 1 else "Sai", color="white", ha="center", va="center")
        ax.set_xticks(range(len(frame.columns)), frame.columns)
        ax.xaxis.tick_top()
        ax.set_yticks(range(len(frame)), cases.name)
        ax.set_title(title, pad=12)
    fig.suptitle("Phát lại HTML tĩnh của 8 trang dự kiến hợp pháp", fontsize=16)
    fig.supxlabel("Cùng dữ liệu HTML và RDAP/DNS cho hai cách nhập URL • DNS không thu thập được", fontsize=10)
    fig.savefig(folder / "regression.png", dpi=125)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=RESULTS)
    parser.add_argument("--build", action="store_true")
    parser.add_argument("--capture", action="store_true")
    parser.add_argument("--snapshots", type=Path)
    args = parser.parse_args()
    if (args.build or args.capture or args.snapshots) and args.output.resolve() == RESULTS.resolve():
        parser.error("Dùng --output khác thư mục kết quả tham chiếu khi thu lại hoặc huấn luyện.")
    args.output.mkdir(parents=True, exist_ok=True)
    if args.build:
        build(args.output / "models")
    if args.capture:
        capture().to_csv(args.output / "backend_vectors.csv", index=False)
    if args.snapshots:
        replay(args.snapshots, pd.read_csv(args.output / "backend_vectors.csv")).to_csv(
            args.output / "snapshot_vectors.csv", index=False)
    evaluate(args.output)
    profile(args.output)
    plot(args.output)
