"""Thực nghiệm Task 08. Chạy từ gốc repo với python analysis/ablation_study.py."""
import hashlib
import json
import sys
from importlib.metadata import version
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import average_precision_score, roc_auc_score

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.scripts.run_external_ref_ablation import (URL_DOMAIN, HTML_DOM, RDAP_DNS,
    make_models, THRESHOLDS, MAX_VALIDATION_FPR)

V2 = ROOT / "PhishShield_Week4_Model_Training_V2_Results"
OUT = ROOT / "results/ablation"
FULL = URL_DOMAIN + HTML_DOM + RDAP_DNS
MODELS = ["XGBoost", "LightGBM", "Random Forest"]


def configurations():
    cfg = json.loads((ROOT / "config/feature_candidates.json").read_text())
    exclude = cfg["v2_ablation_exclusions"]
    drop = cfg["by_action"]["DROP_CANDIDATE"]
    cuts = dict(A=HTML_DOM + RDAP_DNS, B=RDAP_DNS, C=HTML_DOM, D=[],
                E=exclude["external"], F=exclude["links"], G=drop, H=exclude["html_size"],
                I=["IsHTTPS"], J=["LineOfCode"], K=exclude["network_flags"],
                L=drop + exclude["external"], M=drop + exclude["links"],
                N=drop + exclude["html_size"], O=RDAP_DNS + exclude["external"])
    return {k: [c for c in FULL if c not in removed] for k, removed in cuts.items()}


def data():
    source = ROOT / "PhiUSIIL_Extended_WHOIS_DNS.csv"
    manifest = V2 / "split_manifest_v2.csv"
    audit = json.loads((ROOT / "results/audit/data_leakage_report.json").read_text())
    digest = hashlib.sha256(source.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")).hexdigest()
    if digest != audit["dataset_sha256_crlf"] or hashlib.sha256(manifest.read_bytes()).hexdigest() != audit["manifest_sha256"]:
        raise ValueError("Dữ liệu khác Task 04")
    split = pd.read_csv(manifest).set_index("row_index").split.sort_index()
    df = pd.read_csv(source, usecols=FULL + ["label"]).replace([np.inf, -np.inf], np.nan)
    return df.loc[split == "train"], df.loc[split == "validation"]


def train_models(folder):
    train, val = data()
    configs = configurations()
    base = pd.read_csv(ROOT / "results/v2/validation_baselines.csv").set_index("model")
    np.savez(folder / "validation.npz", y=val.label.to_numpy(), record=val.index.to_numpy()+1)
    for code in ["D"] + [c for c in configs if c != "D"]:
        cols = configs[code]
        for indicator in ([True, False] if set(cols).intersection(RDAP_DNS) else [True]):
            imputer = SimpleImputer(strategy="median", add_indicator=indicator, keep_empty_features=True)
            x = imputer.fit_transform(train[cols])
            z = imputer.transform(val[cols])
            models = make_models()
            models["Random Forest"] = RandomForestClassifier(n_estimators=250, max_depth=18, max_features="sqrt",
                min_samples_leaf=2, max_samples=.8, random_state=42)
            for name, model in models.items():
                model.set_params(n_jobs=-1)
                model.fit(x, train.label)
                if list(model.classes_) != [0, 1]:
                    raise ValueError(name)
                p = (1 - model.booster_.predict(z, num_threads=9) if name == "LightGBM"
                     else model.predict_proba(z)[:, 0])
                ref = base.loc[name]
                flag = p >= ref.threshold
                fp = int((flag & val.label.eq(1)).sum())
                fn = int((~flag & val.label.eq(0)).sum())
                print(code, indicator, name, fp, fn, flush=True)
                if code == "D" and indicator and (fp, fn) != (ref.fp, ref.fn):
                    print("Baseline khác Task 06", flush=True)
                np.savez(folder / f"{code}_{int(indicator)}_{name}.npz", p=p, inputs=x.shape[1])


def sweep(y, p):
    if set(np.unique(y)) != {0, 1} or not np.isfinite(p).all() or (p < 0).any() or (p > 1).any():
        raise ValueError("Nhãn hoặc xác suất không hợp lệ")
    phishing = y == 0
    pos, neg = np.sort(p[phishing]), np.sort(p[~phishing])
    grid = THRESHOLDS.astype(p.dtype)
    fn = np.searchsorted(pos, grid, side="left")
    tn = np.searchsorted(neg, grid, side="left")
    tp, fp = len(pos) - fn, len(neg) - tn
    f1 = 2 * tp / (2 * tp + fp + fn)
    macro = (f1 + 2 * tn / (2 * tn + fp + fn)) / 2
    return pd.DataFrame(dict(threshold=THRESHOLDS, fp=fp, fn=fn, tp=tp, tn=tn,
        fpr=fp/len(neg), fnr=fn/len(pos), recall=tp/len(pos),
        precision=np.divide(tp, tp + fp, out=np.zeros_like(f1), where=(tp + fp) > 0),
        accuracy=(tp + tn)/len(y), f1_phishing=f1, f1_macro=macro,
        pr_auc=average_precision_score(phishing, p), roc_auc=roc_auc_score(phishing, p)))


def select(frame):
    # PR-AUC không thay đổi theo ngưỡng trong cùng lượt huấn luyện.
    ok = frame[frame.fpr <= MAX_VALIDATION_FPR]
    if ok.empty:
        return frame.sort_values(["fpr", "f1_macro"], ascending=[True, False]).index[0]
    return ok.sort_values(["f1_macro", "recall", "threshold"], ascending=False).index[0]


def report(folder, output=OUT):
    output.mkdir(parents=True, exist_ok=True)
    configs = configurations()
    ref = pd.read_csv(ROOT / "results/v2/validation_baselines.csv").set_index("model")
    cases = pd.read_csv(ROOT / "results/v2/shap_cases.csv")
    watch = cases.loc[cases.outcome.isin(["FP", "FN"]), "record"].unique()
    with np.load(folder / "validation.npz") as raw:
        y, record = raw["y"], raw["record"]
    ids = np.flatnonzero(np.isin(record, watch))
    if len(ids) != len(watch):
        raise ValueError("Thiếu mẫu Task 07")
    results, examples, decisions = [], [], {}
    for code, cols in configs.items():
        for indicator in ([True, False] if set(cols).intersection(RDAP_DNS) else [True]):
            for name in MODELS:
                with np.load(folder / f"{code}_{int(indicator)}_{name}.npz") as raw:
                    p, inputs = raw["p"], int(raw["inputs"])
                table = sweep(y, p)
                info = dict(config=code, model=name, indicator=indicator, columns=len(cols), inputs=inputs)
                for mode, i in [("fixed", 100), ("v2", round(ref.loc[name, "threshold"]*200)),
                                ("selected", select(table))]:
                    result = table.loc[i].to_dict()
                    for key in ["tp", "fp", "tn", "fn"]:
                        result[key] = int(result[key])
                    results.append(dict(**info, mode=mode, **result))
                    flags = p >= float(result["threshold"])
                    decisions[code, indicator, name, mode] = flags != (y == 0)
                    if mode == "selected":
                        for j in ids:
                            examples.append(dict(**info, record=record[j], label=y[j],
                                p_phishing=p[j], threshold=result["threshold"], predicted=int(not flags[j])))
    baseline_check = []
    for name in MODELS:
        previous = cases[cases.model.eq(name) & cases.outcome.isin(["FP", "FN"])]
        saved = np.isin(record, previous.record)
        rerun = decisions["D", True, name, "v2"]
        for label, kind in [(1, "FP"), (0, "FN")]:
            mask = y == label
            baseline_check.append(dict(model=name, threshold=ref.loc[name,"threshold"], outcome=kind,
                task07=int((saved & mask).sum()), rerun=int((rerun & mask).sum()),
                corrected_records=" ".join(map(str, record[saved & ~rerun & mask])),
                introduced_records=" ".join(map(str, record[~saved & rerun & mask]))))
    pd.DataFrame(baseline_check).to_csv(output / "baseline_check.csv", index=False)
    metadata = dict(seed=42, train_rows=141477, validation_rows=len(y), test_scored=False,
                    fits=len(results)//3, grid_points=len(THRESHOLDS), max_validation_fpr=MAX_VALIDATION_FPR,
                    packages={k:version(k) for k in ["numpy","pandas","scikit-learn","lightgbm"]})
    import xgboost
    metadata["packages"]["xgboost"] = xgboost.__version__
    (output / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf8")
    pairs = []
    comparisons = ["DE","BO","DF","DH","DI","DJ","DK","DG","GL","GM","GN","AC","BD"]
    for (code, indicator, name, mode), errors in decisions.items():
        references = [(a, indicator) for a, b in comparisons if b == code]
        if not indicator:
            references.append((code, True))
        for original, flag in references:
            key = (original, flag, name, mode)
            if key not in decisions:
                key = (original, True, name, mode)
            before = decisions[key]
            pairs.append(dict(reference=original, config=code, model=name, mode=mode,
                              reference_indicator=key[1], indicator=indicator,
                              corrected=int((before & ~errors).sum()), introduced=int((errors & ~before).sum()),
                              delta_errors=int(errors.sum()-before.sum()),
                              delta_fp=int(errors[y == 1].sum()-before[y == 1].sum()),
                              delta_fn=int(errors[y == 0].sum()-before[y == 0].sum())))
    for file, rows in [("model_comparison", results), ("paired_changes", pairs), ("task07_cases", examples)]:
        pd.DataFrame(rows).to_csv(output / f"{file}.csv", index=False, float_format="%.12g")
    (output / "feature_sets.json").write_text(json.dumps(configs, indent=2) + "\n", encoding="utf8")


def plot(output=OUT):
    from matplotlib.figure import Figure
    from matplotlib.colors import LogNorm
    df = pd.read_csv(output / "model_comparison.csv")
    df = df[df.indicator & df["mode"].eq("selected")].copy()
    df["errors"] = df.fp + df.fn
    fig = Figure(figsize=(9, 8), layout="constrained")
    ax = fig.subplots()
    data = df.pivot(index="config", columns="model", values="errors")[MODELS]
    ax.imshow(data + 1, aspect="auto", norm=LogNorm(vmin=1, vmax=data.values.max()+1), cmap="Blues")
    labels = ["Chỉ URL", "URL + HTML", "URL + RDAP/DNS", "Đủ 66 cột", "D bỏ liên kết ngoài",
              "D bỏ 3 cột liên kết", "62 ứng viên", "D bỏ 6 cột quy mô HTML", "D bỏ IsHTTPS",
              "D bỏ LineOfCode", "D bỏ 2 cờ mạng", "G bỏ liên kết ngoài", "G bỏ 3 cột liên kết",
              "G bỏ 6 cột quy mô HTML", "B bỏ liên kết ngoài"]
    ax.set_yticks(range(len(data)), [f"{k}   {v}" for k, v in zip(data.index, labels)])
    ax.set_xticks(range(3), MODELS)
    ax.xaxis.tick_top()
    for i, row in enumerate(data.values):
        for j, n in enumerate(row):
            ax.text(j, i, str(n), ha="center", va="center", color="white" if n >= 25 else "#102746")
    ax.set_title("Số lỗi trên 47.159 mẫu Validation • FP + FN", fontsize=16, pad=18)
    ax.set_xlabel("Ngưỡng chọn riêng trên Validation · Bật cờ thiếu nếu có dữ liệu thiếu · Màu theo log(1 + số lỗi)")
    fig.savefig(output / "ablation_summary.png", dpi=135)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temp:
        train_models(Path(temp))
        report(Path(temp))
    plot()
