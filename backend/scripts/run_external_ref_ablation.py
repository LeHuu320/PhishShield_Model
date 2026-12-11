"""Ablation study for NoOfExternalRef using the V2 domain-disjoint split.

This script intentionally uses Train + Validation only. It does not load or
score the Test split. Run from the repository root:
    python backend/scripts/run_external_ref_ablation.py

Outputs are written to PhishShield_Week4_Model_Training_V2_Results/ablation/.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import Pipeline
from xgboost import XGBClassifier
from lightgbm import LGBMClassifier

ROOT = Path(__file__).resolve().parents[2]
INPUT_FILE = ROOT / "PhiUSIIL_Extended_WHOIS_DNS.csv"
OUTPUT_DIR = ROOT / "PhishShield_Week4_Model_Training_V2_Results" / "ablation"
RANDOM_STATE = 42
MAX_VALIDATION_FPR = 0.01
THRESHOLDS = np.linspace(0.0, 1.0, 201)

URL_DOMAIN = [
    "URLLength", "DomainLength", "IsDomainIP", "TLDLength",
    "NoOfSubDomain", "HasObfuscation", "NoOfObfuscatedChar",
    "ObfuscationRatio", "NoOfLettersInURL", "LetterRatioInURL",
    "NoOfDegitsInURL", "DegitRatioInURL", "NoOfEqualsInURL",
    "NoOfQMarkInURL", "NoOfAmpersandInURL",
    "NoOfOtherSpecialCharsInURL", "SpacialCharRatioInURL", "IsHTTPS",
    "CharContinuationRate",
]
HTML_DOM = [
    "LineOfCode", "LargestLineLength", "HasTitle",
    "DomainTitleMatchScore", "URLTitleMatchScore", "HasFavicon",
    "Robots", "IsResponsive", "NoOfURLRedirect", "NoOfSelfRedirect",
    "HasDescription", "NoOfPopup", "NoOfiFrame",
    "HasExternalFormSubmit", "HasSocialNet", "HasSubmitButton",
    "HasHiddenFields", "HasPasswordField", "Bank", "Pay", "Crypto",
    "HasCopyrightInfo", "NoOfImage", "NoOfCSS", "NoOfJS",
    "NoOfSelfRef", "NoOfEmptyRef", "NoOfExternalRef",
]
RDAP_DNS = [
    "DomainAgeDays", "DomainUpdatedAgeDays", "DomainExpirationDays",
    "HasRegistrar", "RDAPNameServerCount", "DomainStatusCount",
    "HasDNSSEC", "RDAPSuccess", "NumberOfIPv4", "NumberOfIPv6",
    "DNSNameServerCount", "HasMXRecord", "MXRecordCount",
    "HasTXTRecord", "TXTRecordCount", "HasCNAME", "CNAMERecordCount",
    "AverageTTL", "DNSSuccess",
]
EXCLUDED = ["URLSimilarityIndex", "TLDLegitimateProb", "URLCharProb"]


def make_models():
    return {
        "XGBoost": XGBClassifier(
            n_estimators=300, max_depth=7, learning_rate=0.05,
            subsample=0.8, colsample_bytree=0.8, reg_lambda=1.0,
            objective="binary:logistic", eval_metric="logloss",
            tree_method="hist", n_jobs=-1, random_state=RANDOM_STATE,
        ),
        "LightGBM": LGBMClassifier(
            n_estimators=300, learning_rate=0.05, num_leaves=31,
            colsample_bytree=0.8, subsample=0.8, subsample_freq=1,
            reg_lambda=1.0, n_jobs=-1, random_state=RANDOM_STATE,
            verbosity=-1,
        ),
    }


def evaluate(y_true, p_phishing, threshold):
    # label 0 = phishing; probability >= threshold predicts phishing (0).
    pred = np.where(p_phishing >= threshold, 0, 1)
    cm = confusion_matrix(y_true, pred, labels=[0, 1])
    tp, fn, fp, tn = map(int, (cm[0, 0], cm[0, 1], cm[1, 0], cm[1, 1]))
    fpr = fp / (fp + tn) if fp + tn else float("nan")
    fnr = fn / (fn + tp) if fn + tp else float("nan")
    y_phishing = (np.asarray(y_true) == 0).astype(int)
    return {
        "Threshold": float(threshold),
        "Accuracy": float(accuracy_score(y_true, pred)),
        "Precision_Phishing": float(precision_score(y_true, pred, pos_label=0, zero_division=0)),
        "Recall_Phishing": float(recall_score(y_true, pred, pos_label=0, zero_division=0)),
        "F1_Phishing": float(f1_score(y_true, pred, pos_label=0, zero_division=0)),
        "F1_Macro": float(f1_score(y_true, pred, average="macro", zero_division=0)),
        "Validation_FPR": float(fpr),
        "Validation_FNR": float(fnr),
        "TP_Phishing": tp, "FN_Phishing": fn, "FP_Phishing": fp, "TN_Phishing": tn,
        "PR_AUC_Phishing": float(average_precision_score(y_phishing, p_phishing)),
        "ROC_AUC_Phishing": float(roc_auc_score(y_phishing, p_phishing)),
    }


def choose_threshold(y_true, probabilities):
    rows = [evaluate(y_true, probabilities, float(t)) for t in THRESHOLDS]
    feasible = [r for r in rows if r["Validation_FPR"] <= MAX_VALIDATION_FPR]
    if feasible:
        return sorted(
            feasible,
            key=lambda r: (r["F1_Macro"], r["PR_AUC_Phishing"],
                           r["Recall_Phishing"], r["Threshold"]),
            reverse=True,
        )[0]
    return sorted(rows, key=lambda r: (r["Validation_FPR"], r["F1_Macro"]))[0]


def main():
    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"Missing {INPUT_FILE}. Run this script from a checkout containing the extended CSV."
        )
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(INPUT_FILE, low_memory=False)
    required = set(["label", "Domain"] + URL_DOMAIN + HTML_DOM + RDAP_DNS + EXCLUDED)
    missing = sorted(required - set(df.columns))
    if missing:
        raise ValueError(f"Dataset missing required columns: {missing}")

    y = pd.to_numeric(df["label"], errors="raise").astype("int8").reset_index(drop=True)
    if set(y.unique()) != {0, 1}:
        raise ValueError("Expected labels 0=Phishing and 1=Legitimate.")
    groups = (
        df["Domain"].fillna("").astype(str).str.strip().str.lower().str.rstrip(".")
        .reset_index(drop=True)
    )
    empty = groups.eq("")
    groups.loc[empty] = [f"__missing_domain_{i}" for i in groups.index[empty]]

    # Reproduce the V2 nested StratifiedGroupKFold split exactly.
    indices = np.arange(len(df))
    outer = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=RANDOM_STATE)
    dev_idx, test_idx = next(outer.split(indices, y, groups))
    inner = StratifiedGroupKFold(n_splits=4, shuffle=True, random_state=RANDOM_STATE + 1)
    dev_y = y.iloc[dev_idx].reset_index(drop=True)
    dev_groups = groups.iloc[dev_idx].reset_index(drop=True)
    train_local, val_local = next(inner.split(np.arange(len(dev_idx)), dev_y, dev_groups))
    train_idx, val_idx = dev_idx[train_local], dev_idx[val_local]

    # Explicitly verify domain isolation; test indices are created only to reproduce
    # the exact split and are not used for fitting, threshold selection or scoring.
    train_groups = set(groups.iloc[train_idx])
    val_groups = set(groups.iloc[val_idx])
    assert not (train_groups & val_groups)
    assert not (set(train_idx) & set(val_idx))
    del test_idx

    all_features = [c for c in URL_DOMAIN + HTML_DOM + RDAP_DNS if c not in EXCLUDED]
    url_html = [c for c in URL_DOMAIN + HTML_DOM if c not in EXCLUDED]
    configurations = {
        "URL_Domain_HTML_DOM_47": url_html,
        "URL_Domain_HTML_DOM_46_without_NoOfExternalRef": [
            c for c in url_html if c != "NoOfExternalRef"
        ],
        "All_Three_Groups_66": all_features,
        "All_Three_Groups_65_without_NoOfExternalRef": [
            c for c in all_features if c != "NoOfExternalRef"
        ],
    }
    for name, columns in configurations.items():
        if len(columns) != len(set(columns)) or "NoOfExternalRef" in columns and "without_NoOfExternalRef" in name:
            raise AssertionError(f"Invalid feature list: {name}")

    for col in set(URL_DOMAIN + HTML_DOM + RDAP_DNS):
        df[col] = pd.to_numeric(df[col], errors="coerce").replace([np.inf, -np.inf], np.nan)

    rows = []
    importance_rows = []
    y_train, y_val = y.iloc[train_idx], y.iloc[val_idx]

    for config_name, features in configurations.items():
        X_train = df.iloc[train_idx][features]
        X_val = df.iloc[val_idx][features]
        for model_name, estimator in make_models().items():
            pipe = Pipeline([
                ("imputer", SimpleImputer(
                    strategy="median", add_indicator=True, keep_empty_features=True
                )),
                ("model", estimator),
            ])
            start = time.perf_counter()
            pipe.fit(X_train, y_train)
            fit_seconds = time.perf_counter() - start
            classes = list(pipe.named_steps["model"].classes_)
            p_val = pipe.predict_proba(X_val)[:, classes.index(0)]
            selected = choose_threshold(y_val, p_val)
            at_half = evaluate(y_val, p_val, 0.5)
            rows.append({
                "Configuration": config_name,
                "Model": model_name,
                "FeatureCount": len(features),
                "Fit_seconds": fit_seconds,
                **{f"At_0.5_{k}": v for k, v in at_half.items()},
                **{f"Selected_{k}": v for k, v in selected.items()},
            })

            model = pipe.named_steps["model"]
            if hasattr(model, "feature_importances_"):
                names = pipe.named_steps["imputer"].get_feature_names_out(features)
                for feature, importance in zip(names, model.feature_importances_):
                    importance_rows.append({
                        "Configuration": config_name,
                        "Model": model_name,
                        "Feature": feature,
                        "Importance": float(importance),
                    })
            print(
                f"{config_name} | {model_name} | "
                f"Validation F1-macro={selected['F1_Macro']:.6f} | "
                f"FPR={selected['Validation_FPR']:.6f} | "
                f"threshold={selected['Threshold']:.3f}"
            )

    pd.DataFrame(rows).to_csv(OUTPUT_DIR / "external_ref_ablation_validation.csv", index=False)
    pd.DataFrame(importance_rows).to_csv(
        OUTPUT_DIR / "external_ref_ablation_feature_importance.csv", index=False
    )
    metadata = {
        "dataset": str(INPUT_FILE.name),
        "random_state": RANDOM_STATE,
        "split": "same nested StratifiedGroupKFold as V2",
        "train_rows": int(len(train_idx)),
        "validation_rows": int(len(val_idx)),
        "train_validation_domain_overlap": 0,
        "test_used": False,
        "max_validation_fpr": MAX_VALIDATION_FPR,
        "note": "No Test scoring or threshold tuning. Compare 47 vs 46 and 66 vs 65 features.",
    }
    (OUTPUT_DIR / "external_ref_ablation_metadata.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
