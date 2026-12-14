"""97–105. Kiểm toán dữ liệu tại chỗ, không thực thi notebook hay truy cập URL."""
from pathlib import Path
from urllib.parse import urlsplit
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from analysis.v3.dataset import ROOT, group, sha
from analysis.v3.multi import models, write
from analysis.v33.audit import data
from analysis.v33.train import fit_model, evaluate, predict
from analysis.v34.train import audit
from backend.app.services.model_loader import load_v34
from backend.app.services.multisource_v3 import NETWORK, NET, HOST

OUT = ROOT/"results/v35"


def run(df, out):
    out.mkdir(exist_ok=True, parents=True)
    source = ROOT/"PhiUSIIL_Extended_WHOIS_DNS.csv"
    raw = pd.read_csv(source, usecols=["URL","Domain","label",*NETWORK])
    host = raw.URL.map(lambda u: urlsplit(u if "://" in u else "https://"+u).hostname or "")
    domain = raw.Domain.str.lower().str.rstrip(".")
    match = host.str.rstrip(".") == domain
    registered = raw.URL.map(group)
    summary = dict(rows=len(raw), csv_sha256=sha(source),
                   notebook_sha256=sha(ROOT/"TrichXuatDacTrung_WHOIS_DNS.ipynb"),
                   hostname_match=int(match.sum()), registered_match=int((registered==domain).sum()),
                   hostname_differs_from_registered=int((host!=registered).sum()),
                   cross_split=int((df.groupby("domain_id").split.nunique()>1).sum()),
                   conflicting_labels=int((df.groupby("domain_id").label.nunique()>1).sum()),
                   negative_updated=int(raw.DomainUpdatedAgeDays.lt(0).sum()))
    summary["www_rate_by_label"] = {str(k):float(x.str.startswith("www.").mean())
                                    for k,x in domain.groupby(raw.label)}
    write(out/"audit.json",summary)
    rows = []
    for col in NETWORK:
        for label, part in raw.groupby("label"):
            x = part[col]
            rows.append(dict(feature=col, label=label, n=len(x), missing=x.isna().mean(),
                             zero=x.eq(0).mean(), p10=x.quantile(.1), median=x.median(),
                             p90=x.quantile(.9), included=col in NET))
    pd.DataFrame(rows).to_csv(out/"distribution.csv",index=False)
    ages = pd.cut(raw.DomainAgeDays, [-np.inf,0,30,365,1825,3650,np.inf])
    pd.crosstab(ages, raw.label).to_csv(out/"ages.csv")
    signals = []
    for k in NETWORK:
        x = raw[k]
        signals.append(dict(feature=k, auc_missing=roc_auc_score(raw.label.eq(0),x.isna()),
                            auc_zero=roc_auc_score(raw.label.eq(0),x.eq(0))))
    pd.DataFrame(signals).to_csv(out/"availability.csv",index=False)
    fit = df[df.eligible]
    test = fit[fit.split=="test"]
    old = load_v34("network")
    pd.DataFrame(audit(old,test,"v34_network")).to_csv(out/"importance.csv",index=False)
    p = predict(old,test)
    mask = []
    for key, cols in [(k,[k]) for k in NET]+[("rdap",NET[:7]),("dns",NET[7:]),("all",NET)]:
        copy = test.copy()
        copy[list(cols)] = np.nan
        q = predict(old,copy)
        mask.append(dict(mask=key, mean_abs_shift=np.abs(p-q).mean(),
            changed=int(((p>=old["threshold"])!=(q>=old["threshold"])).sum()), **evaluate(old,copy)))
    pd.DataFrame(mask).to_csv(out/"masking.csv",index=False)
    print(summary,flush=True)
    rows = [dict(removed="none",**evaluate(old,test))]
    for k in NET:
        fields = [name for name in HOST+NET if name!=k]
        model, _ = fit_model(fit, fields, dict(models())["LGB"])
        rows.append(dict(removed=k,**evaluate(model,test)))
        print(k, rows[-1]["f1"],flush=True)
    pd.DataFrame(rows).to_csv(out/"ablation.csv",index=False)


if __name__ == "__main__":
    run(data(), OUT)
