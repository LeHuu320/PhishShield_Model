"""63–65. Độ nhạy của mô hình đã phát hành. Không gọi mạng."""
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np
import pandas as pd

from backend.app.services.model_loader import load_v3
from backend.app.services.multisource_v3 import NET, PROFILES
from analysis.v3.multi import historical
from analysis.v3.dataset import ROOT
from analysis.v3.validate_multi import score

OUT = ROOT / "results/v33"


def data():
    with TemporaryDirectory() as tmp:
        return historical(Path(tmp), include_unavailable=True)


def audit(df):
    OUT.mkdir(exist_ok=True, parents=True)
    test = df.loc[(df.split == 'test') & df.eligible]
    cols = list(PROFILES['main'])
    imputer = load_v3('main')['pipeline']['imputer']
    importance = pd.read_csv(ROOT / 'results/v32/importance.csv')
    shares = importance[importance.role == 'main'].set_index('feature').share
    rows = []
    baseline, p = score(test, 'main')
    for name, median in zip(cols, imputer.statistics_):
        permuted = test[cols].copy()
        permuted[name] = np.random.default_rng(42).permutation(permuted[name])
        action, q = score(permuted, 'main')
        rows.append(dict(feature=name, imputed=median, missing=int(test[name].isna().sum()),
                         shap_share=shares[name], mean_abs_shift=np.abs(q-p).mean(),
                         changed_alerts=int(((baseline=='alert') != (action=='alert')).sum())))
    pd.DataFrame(rows).sort_values('shap_share', ascending=False).to_csv(OUT/'features.csv', index=False)
    masks = {'no_image':df.NoOfImage.eq(0), 'no_title':df.HasTitle.eq(0)}
    masks['neither'] = masks['no_image'] & masks['no_title']
    masks['neither_with_scripts'] = masks['neither'] & df.NoOfJS.gt(0)
    masks['no_social_copyright'] = df.HasSocialNet.eq(0) & df.HasCopyrightInfo.eq(0)
    rows = []
    for key, mask in masks.items():
        for split, part in df.loc[mask].groupby('split'):
            rows.append(dict(pattern=key, split=split, phishing=int(part.label.eq(0).sum()),
                             legitimate=int(part.label.eq(1).sum())))
    pd.DataFrame(rows).to_csv(OUT/'patterns.csv', index=False)
    rows = []
    # Giữ nguyên cấu hình main để cô lập ảnh hưởng của điền thiếu.
    for k, fields in [('rdap', NET[:7]), ('dns', NET[7:]), ('both', NET)]:
        changed = test[cols].copy()
        observed = changed[list(fields)].notna().any(axis=1).to_numpy()
        changed[list(fields)] = np.nan
        action, q = score(changed, 'main')
        for label in (0,1):
            subset = observed & test.label.eq(label).to_numpy()
            rows.append(dict(mask=k, label=label, rows=int(subset.sum()),
                             before=int((baseline[subset]=='alert').sum()), after=int((action[subset]=='alert').sum()),
                             changed=int(((action[subset]=='alert') != (baseline[subset]=='alert')).sum()),
                             mean_abs_shift=np.abs(p[subset]-q[subset]).mean()))
    pd.DataFrame(rows).to_csv(OUT/'masking.csv', index=False)


if __name__ == '__main__':
    audit(data())
