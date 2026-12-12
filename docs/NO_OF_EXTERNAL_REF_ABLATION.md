# NoOfExternalRef ablation study

## Why this experiment exists

The earlier artifact at PhishShield_LeakageControlled/xgboost_feature_importance.csv reports NoOfExternalRef importance = 0.80895805 (about 80.9%) for that older 66-feature XGBoost model. This is a strong warning that the model may rely heavily on one HTML/DOM count. It is **not** the importance value for the newer V2 artifact, and feature importance is not proof of causation.

## Run

From the repository root, with the project dependencies installed:

    python backend/scripts/run_external_ref_ablation.py

The script reproduces the nested StratifiedGroupKFold split used in V2 (random_state 42), then compares:
- URL + Domain + HTML/DOM: 47 features
- Same group without NoOfExternalRef: 46 features
- All three groups: 66 features
- All three groups without NoOfExternalRef: 65 features

Models: XGBoost and LightGBM with the V2 hyperparameters.

## Leakage-safe protocol

- Fit only on Train.
- Select threshold using Validation with FPR <= 1% where feasible.
- Report both threshold=0.5 and the selected Validation operating point.
- Do not load, score, or tune on Test.
- The script writes CSV/JSON results to PhishShield_Week4_Model_Training_V2_Results/ablation/.

## Interpretation

Compare FPR, FNR, Recall_Phishing, F1_Macro and PR_AUC_Phishing between each full/ablated pair. A large degradation after removing NoOfExternalRef suggests the model depends on that feature; a small degradation suggests the model can use other signals. Neither result alone establishes that the feature is invalid.

If the ablated model performs acceptably, consider the ablated configuration as a candidate, but only after checking feature parity and independent real-world evaluation. Do not promote it based on Validation alone.

## Task 08

The expanded [Task 08 experiment](ABLATION_STUDY.md) includes both original pairs
(B versus O and D versus E) and all three algorithms. It reads the saved V2 split
and writes to results/ablation. Reproduce those results with
`python analysis/ablation_study.py`. The older standalone script above uses a
different output directory.
