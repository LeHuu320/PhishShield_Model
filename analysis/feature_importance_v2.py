"""Phân tích ba mô hình V2. Chỉ nạp các bundle đã tin cậy trong repo."""
import hashlib
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from matplotlib.figure import Figure

ROOT = Path(__file__).resolve().parents[1]
V2 = ROOT / "PhishShield_Week4_Model_Training_V2_Results"
OUT = ROOT / "results/v2"
SEED, REPEATS = 42, 3
MODELS = ["XGBoost", "LightGBM", "Random Forest"]


def metrics(y, prob, threshold):
    phishing = y == 0
    flagged = prob >= threshold
    fp = int((flagged & ~phishing).sum())
    fn = int((~flagged & phishing).sum())
    tp, tn = int(phishing.sum()) - fn, int((~phishing).sum()) - fp
    f1 = tp / (2 * tp + fp + fn) + tn / (2 * tn + fp + fn)
    return dict(f1_macro=f1, fp=fp, fn=fn, fpr=fp / (tn + fp), fnr=fn / (tp + fn))


def parent(name):
    return name.removeprefix("missingindicator_")


def groups(cols):
    return {"URL": cols[:19], "HTML": cols[19:47], "RDAP_DNS": cols[47:],
            "links": ["NoOfExternalRef", "NoOfSelfRef", "NoOfEmptyRef"],
            "html_size": ["LineOfCode", "NoOfExternalRef", "NoOfSelfRef", "NoOfImage", "NoOfJS", "NoOfCSS"]}


def permute(x, indices, order):
    result = x.copy()
    result[:, indices] = x[np.ix_(order, indices)]
    return result


def run():
    OUT.mkdir(exist_ok=True, parents=True)
    source = ROOT / "PhiUSIIL_Extended_WHOIS_DNS.csv"
    manifest = V2 / "split_manifest_v2.csv"
    audit = json.loads((ROOT / "results/audit/data_leakage_report.json").read_text())
    sha = hashlib.sha256(source.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")).hexdigest()
    if sha != audit["dataset_sha256_crlf"] or hashlib.sha256(manifest.read_bytes()).hexdigest() != audit["manifest_sha256"]:
        raise ValueError("CSV hoặc manifest khác Task 04")
    split = pd.read_csv(manifest).set_index("row_index").split.sort_index()
    bundles = {name: joblib.load(V2 / f"phishshield_{role}_model_v2.joblib")
               for name, role in zip(MODELS, ["main", "backup"])}
    cols = list(bundles["XGBoost"]["feature_columns"])
    config = json.loads((ROOT / "config/feature_candidates.json").read_text())
    if len(cols) != 66 or any(set(groups(cols)[g]) != set(groups(config["feature_order"])[g]) for g in ("URL", "HTML", "RDAP_DNS")):
        raise ValueError("Sai thứ tự cột")
    df = pd.read_csv(source, usecols=cols + ["label"]).replace([np.inf, -np.inf], np.nan)
    train, val = (df.loc[split.eq(key)] for key in ("train", "validation"))
    del df
    thresholds = pd.read_csv(V2 / "validation_selected_thresholds_v2.csv")
    thresholds = thresholds[thresholds.Configuration == "All_Three_Groups"].set_index("Model")
    val_x, y = val[cols], val.label.to_numpy()
    old = pd.read_csv(ROOT / "PhishShield_LeakageControlled/xgboost_feature_importance.csv")
    legacy = old.groupby(old.Feature.map(parent)).Importance.sum()
    rng = np.random.default_rng(SEED)
    orders = [rng.permutation(len(y)) for _ in range(REPEATS)]
    rows, baselines, native, transformed = [], [], [], []
    for name in MODELS:
        ref = thresholds.loc[name]
        threshold = float(ref.Threshold)
        if name in bundles:
            b = bundles[name]
            if list(b["feature_columns"]) != cols or b["threshold"] != threshold or b["dataset_sha256"] != sha:
                raise ValueError(name)
            pipe = b["pipeline"]
        else:
            pipe = Pipeline([("imputer", SimpleImputer(strategy="median", add_indicator=True, keep_empty_features=True)),
                             ("model", RandomForestClassifier(n_estimators=250, max_depth=18, max_features="sqrt",
                              min_samples_leaf=2, max_samples=.8, random_state=SEED, n_jobs=6))])
            pipe.fit(train[cols], train.label)
        model = pipe["model"]
        model.set_params(n_jobs=6)
        names = pipe["imputer"].get_feature_names_out(cols)
        x = np.ascontiguousarray(pipe["imputer"].transform(val_x))
        if list(model.classes_) != [0, 1] or set(map(parent, names)) != set(cols):
            raise ValueError("Sai nhãn hoặc cột")
        if name == "LightGBM":
            predict = lambda a: 1 - model.booster_.predict(a, num_threads=6)
            importance = model.booster_.feature_importance(importance_type="gain")
            kind = "total_gain"
        else:
            predict = lambda a: model.predict_proba(a)[:, 0]
            importance = model.feature_importances_
            kind = "mean_gain" if name == "XGBoost" else "MDI"
        base = metrics(y, predict(x), threshold)
        print(name, base, flush=True)
        if not np.isclose(base["f1_macro"], ref.Validation_F1_Macro, atol=1e-10, rtol=0):
            raise ValueError("Không tái lập được F1 Validation")
        baselines.append(dict(model=name, threshold=threshold, rows=len(y), **base))
        weights = np.asarray(importance, dtype=float)
        weights /= weights.sum()
        for key, value in zip(names, weights):
            transformed.append(dict(model=name, input=key, metric=kind, importance=value))
        targets = {c: [c] for c in cols} | groups(cols)
        for i, (key, members) in enumerate(targets.items()):
            idx = [j for j, col in enumerate(names) if parent(col) in members]
            scope = "feature" if key in cols else "group"
            native.append(dict(model=name, scope=scope, feature=key, metric=kind,
                               importance=weights[idx].sum(),
                               xgb_v1=legacy.loc[members].sum() if name == "XGBoost" else np.nan))
            for repeat, order in enumerate(orders):
                result = metrics(y, predict(permute(x, idx, order)), threshold)
                rows.append(dict(model=name, scope=scope, feature=key, repeat=repeat,
                                 f1_drop=base["f1_macro"] - result["f1_macro"], **result))
            if i % 20 == 0:
                print(name, i, flush=True)
    for filename, records in [("validation_baselines", baselines), ("feature_importance_comparison", native),
                              ("transformed_importance", transformed), ("permutation_repeats", rows)]:
        pd.DataFrame(records).to_csv(OUT / (filename + ".csv"), index=False)
    summary = pd.DataFrame(rows).groupby(["model", "scope", "feature"], as_index=False).agg(
        drop_mean=("f1_drop", "mean"), drop_sd=("f1_drop", "std"), fp_mean=("fp", "mean"), fn_mean=("fn", "mean"))
    summary.sort_values(["model", "scope", "drop_mean"], ascending=[True, True, False]).to_csv(
        OUT / "permutation_importance.csv", index=False)


def plot():
    native = pd.read_csv(OUT / "feature_importance_comparison.csv")
    native = native[native.scope == "feature"].pivot(index="feature", columns="model", values="importance")
    perm = pd.read_csv(OUT / "permutation_importance.csv")
    perm = perm[perm.scope == "feature"].pivot(index="feature", columns="model", values="drop_mean")
    top = native["XGBoost"].nlargest(20).index[::-1]
    fig = Figure(figsize=(12, 8), layout="constrained")
    left, right = fig.subplots(1, 2, sharey=True)
    fig.suptitle("20 đặc trưng đứng đầu theo gain của XGBoost V2", fontsize=17)
    y = np.arange(len(top))
    left.barh(y, native.loc[top, "XGBoost"] * 100, color="#16627B")
    left.set_yticks(y, top)
    left.set_title("Gain trung bình chuẩn hóa (%)")
    left.bar_label(left.containers[0], fmt="%.2f", padding=3, fontsize=9)
    left.set_xlim(0, 100)
    for i, (name, color) in enumerate(zip(MODELS, ["#16627B", "#C04A1B", "#598525"])):
        right.scatter(perm.loc[top, name] * 100, y + (i - 1) * .23,
                      color=color, label=name, s=24)
    right.set_title("Mức giảm F1 macro (điểm %) trên Validation")
    right.legend(loc="lower right", frameon=False)
    right.axvline(0, lw=.6, color="#697A87")
    for ax in (left, right):
        ax.set_axisbelow(True)
        ax.grid(axis="y", color="#DFE6EA")
    fig.savefig(OUT / "feature_importance_top20.png", dpi=125)


if __name__ == "__main__":
    run()
    plot()
