"""Task 17. Chọn cấu hình theo F1 phishing trên Tune, không dùng Test."""
import argparse
import json
from pathlib import Path
import joblib
import lightgbm
import numpy as np
import pandas as pd
import sklearn
import xgboost
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import average_precision_score, confusion_matrix, roc_auc_score
from sklearn.pipeline import Pipeline

from .dataset import COLUMNS, OUT, save, sha
from .splits import load


def candidates():
    common = dict(random_state=42, n_jobs=3)
    for depth in (12, 18):
        yield f"RF_{depth}", RandomForestClassifier(n_estimators=120, max_depth=depth,
                max_samples=.8, min_samples_leaf=2, **common)
    for depth in (4, 7):
        yield f"XGB_{depth}", xgboost.XGBClassifier(n_estimators=300, max_depth=depth,
                learning_rate=.05, tree_method="hist", subsample=.8, colsample_bytree=.8, **common)
    for leaves in (15, 31):
        yield f"LGB_{leaves}", lightgbm.LGBMClassifier(n_estimators=300, num_leaves=leaves,
                learning_rate=.05, colsample_bytree=.8, verbosity=-1, deterministic=True,
                force_col_wise=True, **common)


def metrics(y, prob, threshold):
    tn, fp, fn, tp = map(int, confusion_matrix(np.asarray(y) == 0, prob >= threshold,
                                              labels=[False, True]).ravel())
    return dict(threshold=float(threshold), tp=tp, tn=tn, fp=fp, fn=fn,
                accuracy=(tn+tp)/len(y), precision=tp/max(1, tp+fp), recall=tp/(tp+fn),
                fpr=fp/(tn+fp), f1=2*tp/(2*tp+fp+fn),
                roc_auc=float(roc_auc_score(np.asarray(y) == 0, prob)),
                ap=float(average_precision_score(np.asarray(y) == 0, prob)))


def train(work):
    work.mkdir(parents=True, exist_ok=True)
    data = load()
    fit, tune = [data[data.split == key] for key in ("train", "tune")]
    columns = list(COLUMNS)
    scores = []
    best = None
    for name, model in candidates():
        pipe = Pipeline([("imputer", SimpleImputer(strategy="median", keep_empty_features=True)
                          .set_output(transform="pandas")), ("model", model)])
        pipe.fit(fit[columns], fit.label)
        prob = pipe.predict_proba(tune[columns])[:, 0]
        score = metrics(tune.label, prob, .5)
        scores.append(dict(model=name, **score))
        rank = (score["f1"], -score["fp"], name)
        if best is None or rank > best:
            best = rank
            joblib.dump(pipe, work / "winner.joblib", compress=3)
    pd.DataFrame(scores).to_csv(OUT / "tune.csv", index=False)
    save("training.json", dict(selected=best[-1], train=len(fit), tune=len(tune),
         criterion="max F1 phishing, min FP, name", feature_columns=columns,
         versions=dict(sklearn=sklearn.__version__, lightgbm=lightgbm.__version__,
                       xgboost=xgboost.__version__, numpy=np.__version__, pandas=pd.__version__),
         split_sha256=sha(OUT / "splits.csv.gz"), data_sha256=sha(OUT / "url.csv.gz"),
         pipeline_sha256=sha(work / "winner.joblib")))


def working_dir():
    parser = argparse.ArgumentParser()
    parser.add_argument("work", type=Path)
    return parser.parse_args().work


def winner(work):
    meta = json.loads((OUT / "training.json").read_text())
    path = work / "winner.joblib"
    if sha(path) != meta["pipeline_sha256"] or sha(OUT / "splits.csv.gz") != meta["split_sha256"] or \
            sha(OUT / "url.csv.gz") != meta["data_sha256"]:
        raise ValueError("Mô hình hoặc dữ liệu không khớp Task 17")
    return joblib.load(path)


if __name__ == "__main__":
    train(working_dir())
