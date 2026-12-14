"""106–113. Tái lập ngoại tuyến trên phân vùng cố định. Không tải URL mẫu."""
import argparse
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from analysis.v3.dataset import sha
from analysis.v3.calibrate import choose
from analysis.v3.train import metrics
from analysis.v3.multi import models, write
from analysis.v33.audit import data
from analysis.v33.external import load, SOURCE_SHA
from analysis.v33.train import fit_model, evaluate, predict, sparse
from analysis.v34.train import development
from backend.app.services.schema_v35 import VERSION, PROFILES, UNCERTAIN, RDAP, REDUCED
from backend.app.services.model_loader import load_v3, load_v34


def shell(frame):
    x = sparse(frame)
    for key in UNCERTAIN:
        x[key] = x[key].mask(x[key].eq(0))
    return x


def augment(frame):
    scripts = frame[(frame.split=="train") & frame.NoOfJS.gt(0)]
    missing = shell(scripts.sample(frac=.2, random_state=35))
    missing.loc[missing.index[::2], list(RDAP)] = frame.loc[missing.index[::2], list(RDAP)]
    return pd.concat([frame, missing, sparse(scripts.sample(frac=.15, random_state=42))],
                     ignore_index=True)


def robust(frame):
    # Chỉ làm thiếu dữ liệu trên Train, cùng cơ chế cho cả hai nhãn.
    extra = frame[frame.split=="train"].sample(frac=.25, random_state=135).copy()
    extra[["DNSNameServerCount","CNAMERecordCount","AverageTTL","TXTRecordCount","MXRecordCount"]] = np.nan
    extra.loc[extra.index[::2],"DomainAgeDays"] = np.nan
    return pd.concat([frame, extra], ignore_index=True)


def run(df, ext, out, reduced=False):
    profiles = REDUCED if reduced else PROFILES
    out.mkdir(parents=True, exist_ok=True)
    eligible = df[df.eligible]
    test = eligible[eligible.split=="test"]
    held = ext[ext.split!="train"].copy()
    paired = ext[ext.split=="test"]
    dev = ext[ext.split=="train"].copy()
    if set(held.domain_id) & set(dev.domain_id) or df.groupby("domain_id").split.nunique().max()!=1:
        raise ValueError("Miền trùng giữa các tập")
    dev["split"] = dev.domain_id.map(development)
    dev["domain_id"] = "ext/" + dev.domain_id
    columns = list(profiles["page"])+["label","domain_id","split"]
    page = pd.concat([df[columns],dev[columns]],ignore_index=True)
    rows, tuning, bundles, registry = [], [], {}, {}
    for role, frame in [("main", augment(eligible)), ("network",eligible), ("page",page)]:
        if not reduced and role != "page":
            frame = robust(frame)
        model, scores = fit_model(frame,profiles[role],dict(models())["LGB"])
        model.update(configuration=role, version=VERSION)
        bundles[role] = model
        tuning.append(dict(role=role,**scores))
        file = out/(role+".joblib")
        joblib.dump(model,file,compress=3)
        registry[role] = dict(sha256=sha(file),features=model["feature_columns"],
            calibration=model["calibration"],threshold=model["threshold"],review=model["review_threshold"])
        print(role,scores,flush=True)
    write(out/"registry.json",dict(version=VERSION,promoted=False,models=registry,external_sha256=SOURCE_SHA))
    pd.DataFrame(tuning).to_csv(out/"tune.csv",index=False)
    for name, loader in [("v33",load_v3),("v34",load_v34),("v35",bundles.get)]:
        cases = [("main","historical",test),("page","external_paired",paired),
                 ("page","historical_no_network",df[(df.split=="test") & ~df.eligible])]
        if name != "v33":
            cases += [("network","historical",test),("page","external",held)]
        cases.append(("network" if name=="v34" else "main","simulated_shell",
                      shell(test) if name=="v35" else sparse(test)))
        for role, cohort, sample in cases:
            rows.append(dict(version=name, role=role, cohort=cohort, **evaluate(loader(role),sample)))
    pd.DataFrame(rows).to_csv(out/"comparison.csv",index=False)
    # So sánh trọng số cố định trên cùng quan sát, chọn ngưỡng ngoài Test.
    blend = []
    for weight in (0, .25, .5, .75, 1):
        for split in ("threshold","test"):
            sample = shell(eligible[eligible.split==split])
            p = weight*predict(bundles["main"],sample)+(1-weight)*predict(bundles["network"],sample)
            if split == "threshold":
                threshold = choose(sample.label,p,.02)
            else:
                blend.append(dict(main_weight=weight,**metrics(sample.label,p,threshold)))
    pd.DataFrame(blend).to_csv(out/"fusion.csv",index=False)
    # Không phát hành URL hay bảng nguồn. Dòng đánh số sau bộ lọc cố định của V3.3.
    manifest = held[["label"]].copy()
    manifest["paired"] = held.split.eq("test")
    manifest.to_csv(out/"external_manifest.csv",index_label="filtered_index")


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("external",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--reduced",action="store_true")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Chọn thư mục mới")
    run(data(),load(args.external),args.output,args.reduced)
