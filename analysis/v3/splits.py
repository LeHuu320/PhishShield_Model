"""Task 16. Tách theo miền đăng ký, giữ các miền đã thấy khỏi Test."""
import hashlib
import json

import pandas as pd

from .dataset import OUT, V2, group, source, save, sha

PARTS = ("train", "tune", "calibrate", "threshold", "test")


def partition(groups, old):
    if not old.index.equals(groups.index) or groups.isna().any() or not old.isin(["train", "validation", "test"]).all():
        raise ValueError("Không căn chỉnh được miền và manifest V2")
    priority = old.map({"train": 0, "validation": 1, "test": 2}).groupby(groups).transform("min")
    def assign(name):
        bucket = int(hashlib.sha256(("v3/" + name).encode()).hexdigest(), 16) % 10
        return "tune" if bucket < 4 else "calibrate" if bucket < 7 else "threshold"
    split = priority.map({0: "train", 2: "test"})
    middle = priority.eq(1)
    split.loc[middle] = groups.loc[middle].map(assign)
    if split.isna().any() or split.groupby(groups).nunique().max() != 1:
        raise ValueError("Miền xuất hiện trong nhiều tập")
    return split


def build():
    original, _ = source()
    old = pd.read_csv(V2 / "split_manifest_v2.csv").set_index("row_index").split.sort_index()
    groups = original.URL.map(group)
    assignment = partition(groups, old)
    ids = pd.read_csv(OUT / "url.csv.gz", usecols=["row_index"]).row_index
    manifest = pd.DataFrame(dict(split=assignment, domain_id=pd.factorize(groups, sort=True)[0])).loc[ids]
    path = OUT / "splits.csv.gz"
    manifest.to_csv(path, index_label="row_index", compression=dict(method="gzip", mtime=0))
    counts = pd.crosstab(manifest.split, original.label.loc[ids]).reindex(PARTS)
    if counts.shape != (5, 2) or not (counts > 0).all().all():
        raise ValueError("Cần đủ hai lớp mỗi tập")
    counts.columns = ["phishing", "legitimate"]
    counts["domains"] = manifest.groupby("split").domain_id.nunique()
    counts.to_csv(OUT / "splits.csv")
    save("split_metadata.json", dict(sha256=sha(path), overlap=0, rows=len(ids),
                                   domains=manifest.domain_id.nunique(), psl="tldextract 5.4.0 public"))


def load():
    for file, meta in [("splits.csv.gz", "split_metadata.json"), ("url.csv.gz", "dataset.json")]:
        if sha(OUT / file) != json.loads((OUT / meta).read_text())["sha256"]:
            raise ValueError("Sai mã băm " + file)
    data = pd.read_csv(OUT / "url.csv.gz", index_col="row_index", float_precision="round_trip")
    manifest = pd.read_csv(OUT / "splits.csv.gz", index_col="row_index")
    if not data.index.equals(manifest.index) or not data.index.is_unique:
        raise ValueError("Sai thứ tự manifest")
    return data.join(manifest)


if __name__ == "__main__":
    build()
