"""70–75. Thử nghiệm ngoại tuyến. Không thay mô hình đang phục vụ."""
import argparse
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from analysis.v3.calibrate import choose, reliability
from analysis.v3.dataset import sha
from analysis.v3.multi import models, write
from analysis.v3.splits import PARTS
from analysis.v3.train import metrics
from backend.app.services.calibration_v3 import calibrated, logits
from backend.app.services.model_loader import load_v3
from backend.app.services.multisource_v3 import HOST, NET, PAGE, PROFILES
from .audit import data
from .external import load, COMMON, SOURCE_SHA

SPARSE = ("NoOfImage", "HasTitle", "HasSocialNet", "HasCopyrightInfo", "HasDescription")


def sparse(frame):
    copy = frame.copy()
    copy[list(SPARSE)] = 0
    copy[list(NET[:7])] = np.nan
    return copy


def augment(fit):
    # Mô phỏng thiếu nội dung ở cả hai lớp, chỉ trên Train.
    extra = sparse(fit[fit.NoOfJS.gt(0)].sample(frac=.15, random_state=42))
    return pd.concat([fit, extra], ignore_index=True)


def predict(bundle, table):
    raw = bundle['pipeline'].predict_proba(table[bundle['feature_columns']])[:,0].astype(float)
    return calibrated(raw, bundle['calibration'])


def evaluate(bundle, table):
    p = predict(bundle, table)
    high, low = bundle['threshold'], bundle['review_threshold']
    return dict(n=len(p), **metrics(table.label, p, high), **reliability(table.label,p),
                review=int(((p>=low)&(p<high)).sum()))


def fit_model(source, fields, estimator, augmented=False):
    train, tune, cal, select = [source[source.split==s] for s in PARTS[:-1]]
    if augmented:
        train = augment(train)
    weights = (10 / train.groupby(["domain_id", "label"]).label.transform("size")).clip(upper=1)
    cols = list(fields)
    pipe = Pipeline([("imputer", SimpleImputer(strategy="median", keep_empty_features=True)
                     .set_output(transform="pandas")), ("model", estimator)])
    pipe.fit(train[cols], train.label, model__sample_weight=weights)
    estimator.set_params(n_jobs=1)
    def raw(frame):
        return pipe.predict_proba(frame[cols])[:,0].astype(float)
    prob = raw(tune)
    cutoff = choose(tune.label, prob, .02)
    tuning = metrics(tune.label, prob, cutoff)
    if augmented:
        stress = raw(sparse(tune))
        tuning["stress_fpr"] = float((stress[tune.label==1] >= cutoff).mean())
        tuning["stress_recall"] = float((stress[tune.label==0] >= cutoff).mean())
    reg = LogisticRegression().fit(logits(raw(cal))[:,None], cal.label.eq(0))
    params = dict(slope=float(reg.coef_[0,0]), intercept=float(reg.intercept_[0]))
    if params["slope"] <= 0:
        raise ValueError("Hiệu chỉnh không đồng biến")
    p = calibrated(raw(select), params)
    threshold = choose(select.label, p, .02)
    low = min(threshold, float(np.quantile(p[select.label.eq(0)], .05, method="lower")))
    return dict(pipeline=pipe, model_name=type(estimator).__name__, feature_columns=cols,
                version="3.3.0", label_mapping={0:"Phishing",1:"Legitimate"}, calibration=params,
                threshold=threshold, review_threshold=low), tuning


def run(path, out):
    out.mkdir(parents=True, exist_ok=True)
    df = data()
    eligible = df[df.eligible]
    ext = load(path)
    ext.groupby(['split','label']).size().to_csv(out/'external_counts.csv', header=['n'])
    external_test = ext[ext.split=='test']
    historical = eligible[eligible.split=='test']
    augmented = augment(eligible[eligible.split=='train'])
    coverage = dict(external_sha256=SOURCE_SHA, external_domains=len(ext), overlap=0,
        train_augmented=len(augmented), synthetic_train=len(augmented)-int(eligible.split.eq('train').sum()),
        sparse_external_legit=int(((ext.split=='train') & (ext.label==1) & (ext.NoOfImage==0) & (ext.HasTitle==0)).sum()))
    write(out/'coverage.json', coverage)
    print(coverage, flush=True)
    runs, tune, registry = [], [], {}
    # Chỉ mô hình page dùng dữ liệu bổ sung thật có 9 cột chung. Không ghép DNS hiện tại vào nhãn cũ.
    combined = pd.concat([df.loc[df.split!='test',list(COMMON)+['label','domain_id','split']],
                          ext[ext.split!='test']], ignore_index=True)
    def report(name, bundle, table, cohort):
        runs.append(dict(name=name, cohort=cohort, **evaluate(bundle,table)))
    ablations = {'no_image':('NoOfImage',), 'no_title':('HasTitle',), 'neither':('NoOfImage','HasTitle'),
                 'minus_sparse':SPARSE, 'no_network':NET, 'no_url':HOST, 'no_html':PAGE}
    for key, omit in ablations.items():
        fields = [k for k in PROFILES['main'] if k not in omit]
        bundle, _ = fit_model(eligible, fields, dict(models())['XGB'])
        report(key,bundle,historical,'historical_main')
        report(key,bundle,sparse(historical),'stress')
        print(key,flush=True)
    for role, train, cols in [('main',eligible,PROFILES['main']), ('page',combined,COMMON)]:
        candidates = []
        for family, model in models():
            bundle, scores = fit_model(train,cols,model,role=='main')
            tune.append(dict(role=role,model=family,**scores))
            print(role,family,scores['f1'],flush=True)
            if family != 'RF':
                candidates.append((scores['f1'], family, bundle))
        _, family, bundle = max(candidates, key=lambda t:t[0])
        bundle['configuration'] = role
        file = out/f'{role}.joblib'
        joblib.dump(bundle,file,compress=3)
        registry[role] = dict(sha256=sha(file), family=family, features=list(cols),
                              threshold=bundle['threshold'], review=bundle['review_threshold'],
                              calibration=bundle['calibration'])
        reference = load_v3(role)
        for version, candidate in [('v32',reference),('v33',bundle)]:
            report(version,candidate,historical,'historical_'+role)
            if role=='main':
                report(version,candidate,sparse(historical),'stress')
            else:
                report(version,candidate,df[(df.split=='test') & ~df.eligible],'no_network')
        if role=='page':
            report('v33',bundle,external_test,'external_holdout')
            # Đối chứng cùng lược đồ, chỉ học từ PhiUSIIL.
            pilot, _ = fit_model(df,COMMON,dict(models())[family])
            report('phi_only',pilot,ext,'outside_source')
            report('phi_only',pilot,external_test,'external_holdout')
            for key, group in [('no_image_title',external_test[(external_test.NoOfImage==0)&(external_test.HasTitle==0)]),
                               ('scripts',external_test[external_test.NoOfJS>0])]:
                if group.label.nunique()==2:
                    report('v33',bundle,group,key)
    write(out/'candidate.json',dict(version="3.3.0", promoted=False, models=registry))
    pd.DataFrame(tune).to_csv(out/'tuning.csv',index=False)
    pd.DataFrame(runs).to_csv(out/'comparison.csv',index=False)


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('csv',type=Path)
    cli.add_argument('output',type=Path)
    args = cli.parse_args()
    run(args.csv,args.output)
