"""Chỉ đọc bảng đặc trưng đã công bố. Không mở URL trong tập dữ liệu."""
import hashlib
import pandas as pd
from analysis.v3.dataset import group, ROOT, source, sha
from backend.app.services.url_features_v3 import extract_url_features_v3
from backend.app.services.multisource_v3 import HOST

SOURCE_SHA = "e380235c9ce36c6f59ab5166df8d9530d4a085b4fe0bd61b2d9f639bd3ba4c1b"
COMMON = HOST + ("NoOfImage", "NoOfJS", "NoOfiFrame", "HasTitle", "HasPasswordField")


def partition(domain):
    n = int(hashlib.sha256(("v33/" + domain).encode()).hexdigest(), 16) % 100
    return next(name for limit, name in [(55,"train"),(65,"tune"),(75,"calibrate"),
                                         (85,"threshold"),(100,"test")] if n < limit)


def load(path):
    if sha(path) != SOURCE_SHA:
        raise ValueError("Sai mã băm nguồn đặc trưng ngoài")
    df = pd.read_csv(path)
    excluded = set(source()[0].URL.map(group))
    for file in ("legitimate_websites","deep_links"):
        excluded.update(pd.read_csv(ROOT / f"tests/regression/{file}.csv").url.map(group))
    rows = []
    for r in df.itertuples():
        try:
            domain = group(r.url)
            if domain in excluded or domain != group(r.final_url):
                continue
            features = extract_url_features_v3(r.url)
        except (ValueError, UnicodeError):
            continue
        if not features["TLDLength"]:
            continue
        rows.append(dict(**{k:features[k] for k in HOST}, NoOfImage=r.n_images, NoOfJS=r.n_scripts,
                         NoOfiFrame=r.n_iframes, HasTitle=int(r.title_len > 0),
                         HasPasswordField=r.has_password_field, label=1-int(r.label),
                         domain_id=domain, split=partition(domain)))
    # Loại miền mâu thuẫn nhãn, giữ một quan sát cho mỗi miền.
    data = pd.DataFrame(rows)
    data = data[data.groupby("domain_id").label.transform("nunique")==1].drop_duplicates("domain_id")
    if set(data.domain_id) & excluded or data.groupby("split").label.nunique().to_dict() != dict.fromkeys(
            ["train","tune","calibrate","threshold","test"], 2):
        raise ValueError("Không thể tạo tập ngoài tách miền đủ hai lớp")
    return data.reset_index(drop=True)
