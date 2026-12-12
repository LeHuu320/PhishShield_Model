"""Task 10. Tính lại URL ngoại tuyến và so sánh trên Train/Validation V2."""
import argparse
from pathlib import Path
import sys

import pandas as pd
from sklearn.metrics import f1_score

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from analysis.ablation_study import data, make_models
from backend.app.services.url_feature_extractor import extract_url_features
from backend.app.services.url_features_v3 import COLUMNS, extract_url_features_v3

OUT = ROOT / "results/url_v3"


def transform(urls):
    rows, rejected = {}, []
    for index, url in urls.items():
        try:
            rows[index] = extract_url_features_v3(url)
        except ValueError as exc:
            rejected.append((index, type(exc).__name__))
    return pd.DataFrame.from_dict(rows, orient="index", columns=COLUMNS), rejected


def run(output, export):
    output.mkdir(parents=True, exist_ok=True)
    train, val = data()
    urls = pd.read_csv(ROOT / "PhiUSIIL_Extended_WHOIS_DNS.csv", usecols=["URL"]).URL
    frames, stats, errors = {}, [], []
    for split, original in [("train", train), ("validation", val)]:
        frame, rejected = transform(urls.loc[original.index])
        frames[split] = frame
        errors.extend((split, i, error) for i, error in rejected)
        for label, group in original.groupby("label"):
            kept = frame.loc[frame.index.intersection(group.index)]
            stats.append(dict(split=split, label=label, total=len(group), accepted=len(kept),
                              zero_subdomain_v2=group.loc[kept.index].NoOfSubDomain.eq(0).sum(),
                              zero_subdomain_v3=kept.NoOfSubDomain.eq(0).sum()))
        if export:
            export.mkdir(parents=True, exist_ok=True)
            frame.join(original.label).to_csv(export / f"{split}.csv.gz", index_label="row_index")
    pd.DataFrame(stats).to_csv(output / "coverage.csv", index=False)
    pd.DataFrame(errors, columns=["split", "row_index", "error"]).to_csv(
        output / "rejected.csv", index=False)
    cases = pd.read_csv(ROOT / "tests/regression/legitimate_websites.csv").set_index("case")
    metrics, scores = [], []
    for version, extract in [("csv_v2", extract_url_features), ("shared_v3", extract_url_features_v3)]:
        x, z = frames["train"], frames["validation"]
        if version == "csv_v2":
            x, z = train.loc[x.index, list(COLUMNS)], val.loc[z.index, list(COLUMNS)]
        model = make_models()["XGBoost"].set_params(n_jobs=4)
        model.fit(x, train.loc[x.index, "label"])
        inputs = {version: z}
        if version == "csv_v2":
            inputs["backend_v2"] = pd.DataFrame(
                [extract_url_features(u) for u in urls.loc[z.index]], index=z.index, columns=COLUMNS)
        y = val.loc[z.index, "label"]
        for source, features in inputs.items():
            flag = model.predict_proba(features)[:, 0] >= .5
            fp, fn = (flag & y.eq(1)).sum(), (~flag & y.eq(0)).sum()
            metrics.append(dict(version=source, threshold=.5, fp=fp, fn=fn, fpr=fp/y.eq(1).sum(),
                                phishing_recall=1-fn/y.eq(0).sum(), phishing_f1=f1_score(y.eq(0), flag)))
        inference = "backend_v2" if version == "csv_v2" else version
        for slash in [True, False]:
            features = pd.DataFrame([extract(u if slash else u.removesuffix("/"))
                                     for u in cases.url], columns=COLUMNS)
            for case, p in zip(cases.index, model.predict_proba(features)[:, 0]):
                scores.append(dict(version=inference, case=case, slash=slash,
                                   p_phishing=p, label=int(p < .5)))
    pd.DataFrame(metrics).to_csv(output / "validation.csv", index=False)
    pd.DataFrame(scores).to_csv(output / "cases.csv", index=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=OUT)
    parser.add_argument("--export", type=Path)
    args = parser.parse_args()
    run(args.output, args.export)
