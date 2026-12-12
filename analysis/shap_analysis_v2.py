"""TreeSHAP trên Validation V2. Dùng bundle tin cậy trong repository."""
import hashlib
import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import xgboost as xgb
from matplotlib.figure import Figure
from scipy.special import expit
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline

sys.path.insert(0, str(Path(__file__).resolve().parent))
from feature_importance_v2 import ROOT, V2, OUT, MODELS, groups, parent


def forest_chunk(explainer, x):
    return explainer.shap_values(x, check_additivity=False)[:, :, 1]


def explain(name, model, x):
    if name == "Random Forest":
        import shap
        explainer = shap.TreeExplainer(model, feature_perturbation="tree_path_dependent")
        chunks = joblib.Parallel(n_jobs=6, backend="loky")(
            joblib.delayed(forest_chunk)(explainer, chunk) for chunk in np.array_split(x, 24))
        return np.vstack(chunks), float(explainer.expected_value[1])
    if name == "XGBoost":
        values = model.get_booster().predict(xgb.DMatrix(x, nthread=6), pred_contribs=True)
    else:
        values = model.booster_.predict(x, pred_contrib=True, num_threads=6)
    if not np.allclose(values[:, -1], values[0, -1]):
        raise ValueError("Giá trị nền thay đổi")
    return values[:, :-1].astype(float), float(values[0, -1])


def compute(folder):
    source = ROOT / "PhiUSIIL_Extended_WHOIS_DNS.csv"
    manifest = V2 / "split_manifest_v2.csv"
    audit = json.loads((ROOT / "results/audit/data_leakage_report.json").read_text())
    digest = hashlib.sha256(source.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")).hexdigest()
    if digest != audit["dataset_sha256_crlf"] or hashlib.sha256(manifest.read_bytes()).hexdigest() != audit["manifest_sha256"]:
        raise ValueError("Dữ liệu khác Task 04")
    bundles = {k: joblib.load(V2 / f"phishshield_{role}_model_v2.joblib")
               for k, role in zip(MODELS, ["main", "backup"])}
    cols = list(bundles["XGBoost"]["feature_columns"])
    split = pd.read_csv(manifest).set_index("row_index").split.sort_index()
    data = pd.read_csv(source, usecols=cols + ["label"]).replace([np.inf, -np.inf], np.nan)
    train, val = (data.loc[split.eq(k)] for k in ("train", "validation"))
    del data
    baseline = pd.read_csv(OUT / "validation_baselines.csv").set_index("model")
    for name in MODELS:
        print(name, flush=True)
        ref = baseline.loc[name]
        if name in bundles:
            b = bundles[name]
            if list(b["feature_columns"]) != cols or b["threshold"] != ref.threshold or b["dataset_sha256"] != digest:
                raise ValueError(name)
            pipe = b["pipeline"]
        else:
            pipe = Pipeline([("imputer", SimpleImputer(strategy="median", add_indicator=True, keep_empty_features=True)),
                             ("model", RandomForestClassifier(n_estimators=250, max_depth=18, max_features="sqrt",
                              min_samples_leaf=2, max_samples=.8, random_state=42, n_jobs=6))])
            pipe.fit(train[cols], train.label)
        model = pipe["model"]
        model.set_params(n_jobs=6)
        names = pipe["imputer"].get_feature_names_out(cols).astype(str)
        x = np.ascontiguousarray(pipe["imputer"].transform(val[cols]))
        if list(model.classes_) != [0, 1] or list(names[:66]) != cols:
            raise ValueError("Sai nhãn hoặc cột")
        prob = pipe.predict_proba(val[cols])
        y = val.label.to_numpy()
        flags = prob[:, 0] >= ref.threshold
        if ((flags & (y == 1)).sum(), (~flags & (y == 0)).sum()) != (ref.fp, ref.fn):
            raise ValueError("Số lỗi khác Task 06")
        phi, base = explain(name, model, x)
        total = base + phi.sum(axis=1)
        reconstructed = total if name == "Random Forest" else expit(total)
        err = np.abs(reconstructed - prob[:, 1]).max()
        print("max error", err, flush=True)
        if not np.isfinite(err) or err > 1e-5 or not np.array_equal(1 - reconstructed >= ref.threshold, flags):
            raise ValueError("Không tái lập được dự đoán")
        np.savez(folder / (name + ".npz"), names=names, x=x, y=y, prob=prob[:, 0], phi=phi, base=base,
                 missing=val[cols].isna().to_numpy(), threshold=ref.threshold, record=val.index.to_numpy()+1, err=err)


def outcomes(y, prob, threshold):
    return np.where(prob >= threshold, np.where(y == 0, "TP", "FP"), np.where(y == 1, "TN", "FN"))


def merge_indicators(phi, names):
    cols = list(names[:66])
    merged = phi[:, :66].copy()
    for j, key in enumerate(names[66:], 66):
        merged[:, cols.index(parent(key))] += phi[:, j]
    return merged


def summarize(folder):
    importance, by_group, errors, imputed, meta, cases = [], [], [], [], [], []
    for name in MODELS:
        with np.load(folder / (name + ".npz")) as raw:
            d = dict(raw)
        names, phi, missing = d["names"], d["phi"], d["missing"]
        cols = list(names[:66])
        value = merge_indicators(phi, names)
        outcome = outcomes(d["y"], d["prob"], d["threshold"])
        unit = "probability" if name == "Random Forest" else "log_odds"
        meta.append(dict(model=name, unit=unit, base=float(d["base"]), threshold=float(d["threshold"]),
                         max_error=float(d["err"]), **{k: int((outcome == k).sum()) for k in ("TP","TN","FP","FN")}))
        for j, key in enumerate(names[66:], 66):
            k = cols.index(parent(key))
            if not np.array_equal(missing[:, k], d["x"][:, j].astype(bool)):
                raise ValueError(key)
            for flag in (True, False):
                mask = missing[:, k] == flag
                imputed.append(dict(model=name, feature=cols[k], imputed=flag, rows=int(mask.sum()),
                                    median_fill=d["x"][mask, k][0] if flag and mask.any() else np.nan,
                                    value_mean_abs=np.abs(phi[mask, k]).mean(),
                                    indicator_mean_abs=np.abs(phi[mask, j]).mean(),
                                    indicator_mean_signed=phi[mask, j].mean(),
                                    combined_mean_abs=np.abs(value[mask, k]).mean()))
        for segment in ("ALL", "TP", "TN", "FP", "FN"):
            mask = outcome == segment if segment != "ALL" else np.ones(len(outcome), dtype=bool)
            if not mask.any():
                continue
            arr = value[mask]
            mass = np.abs(arr).mean(axis=0)
            for j, key in enumerate(cols):
                importance.append(dict(model=name, segment=segment, rows=len(arr), feature=key,
                                       mean_abs=mass[j], share=mass[j]/mass.sum(), mean_signed=arr[:, j].mean()))
            for key, members in groups(cols).items():
                idx = [cols.index(c) for c in members]
                by_group.append(dict(model=name, segment=segment, rows=len(arr), group=key,
                                     share=mass[idx].sum()/mass.sum(),
                                     net_mean_abs=np.abs(arr[:, idx].sum(axis=1)).mean(),
                                     net_mean_signed=arr[:, idx].sum(axis=1).mean()))
            if segment == "ALL":
                continue
            ids = np.flatnonzero(mask)
            if segment in ("TP", "TN"):
                ids = [ids[np.argmin(np.abs(d["prob"][ids] - d["threshold"]))]]
            for i in ids:
                order = np.argsort(-np.abs(value[i]), kind="stable")
                info = dict(model=name, record=int(d["record"][i]), outcome=segment,
                            p_phishing=d["prob"][i], threshold=float(d["threshold"]))
                cases.append(dict(**info, top=cols[order[0]], top_shap=value[i, order[0]],
                                  missing_count=int(missing[i].sum())))
                for rank, j in enumerate(order[:8], 1):
                    errors.append(dict(**info, rank=rank, feature=cols[j], imputed=missing[i,j],
                                       input_used=d["x"][i,j], shap_value=phi[i,j],
                                       shap_indicator=value[i,j]-phi[i,j], shap_sum=value[i,j]))
    def save(key, rows):
        pd.DataFrame(rows).to_csv(OUT / ("shap_" + key + ".csv"), index=False, float_format="%.10g")
    save("validation", meta)
    save("groups", by_group)
    save("imputation", imputed)
    save("error_analysis", errors)
    save("cases", cases)
    table = pd.DataFrame(importance)
    table["rank"] = table.groupby(["model","segment"]).mean_abs.rank(method="min", ascending=False)
    save("by_outcome", table[table.segment != "ALL"])
    summary = table[table.segment == "ALL"].copy()
    for file, key in [("feature_importance_comparison","importance"), ("permutation_importance","drop_mean")]:
        df = pd.read_csv(OUT / (file + ".csv"))
        df = df[df.scope == "feature"].copy()
        df[key + "_rank"] = df.groupby("model")[key].rank(method="min", ascending=False)
        summary = summary.merge(df[["model","feature",key,key + "_rank"]], on=["model","feature"],
                                validate="one_to_one")
    save("importance", summary.sort_values(["model","rank"]))


def plots():
    summary = pd.read_csv(OUT / "shap_importance.csv")
    pivot = summary.pivot(index="feature", columns="model", values="share")
    top = pivot["XGBoost"].nlargest(12).index[::-1]
    fig = Figure(figsize=(11, 6.6), layout="constrained")
    ax = fig.subplots()
    y = np.arange(len(top))
    for i, (name, color) in enumerate(zip(MODELS, ["#135F7B", "#C24821", "#518124"])):
        bars = ax.barh(y + (1-i)*.26, pivot.loc[top, name]*100, height=.235, color=color, label=name)
        ax.bar_label(bars, fmt="%.1f", fontsize=8, padding=3)
    ax.set_yticks(y, top)
    ax.set_xlim(0, pivot.loc[top].max().max()*115)
    ax.legend(loc="lower right", frameon=False)
    ax.set_title("12 đặc trưng dẫn đầu XGBoost V2 trên Validation", loc="left", fontsize=16)
    ax.set_xlabel("Tỷ trọng trong tổng SHAP tuyệt đối trung bình của từng mô hình (%)")
    fig.savefig(OUT / "shap_summary.png", dpi=130)
    errors = pd.read_csv(OUT / "shap_error_analysis.csv")
    selected = errors[(errors.model == "XGBoost") & (errors.outcome == "FP")]
    fig = Figure(figsize=(10, 7), layout="constrained")
    axes = fig.subplots(selected.record.nunique(), 1, squeeze=False)
    for ax, (number, part) in zip(axes[:, 0], selected.groupby("record")):
        part = part.iloc[::-1]
        ax.barh(part.feature, part.shap_sum, color=np.where(part.shap_sum < 0, "#B94823", "#16627B"))
        ax.axvline(0, color="#384453", linewidth=.8)
        ax.set_title(f"Bản ghi {number}  ·  Điểm phishing {part.p_phishing.iloc[0]:.2%}", loc="left")
        ax.set_xlabel("← Nghiêng về phishing                 SHAP (log-odds)                 Nghiêng về hợp pháp →")
    fig.suptitle("XGBoost V2  |  8 đóng góp lớn nhất ở mỗi cảnh báo nhầm", fontsize=15)
    fig.savefig(OUT / "shap_false_positives.png", dpi=130)


if __name__ == "__main__":
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as temp:
        compute(Path(temp))
        summarize(Path(temp))
    plots()
