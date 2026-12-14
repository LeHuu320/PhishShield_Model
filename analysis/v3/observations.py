"""Bộ đọc quan sát có nhãn tại thời điểm thu, dùng chung pipeline với ứng dụng."""
import json
import pandas as pd

from backend.app.services.feature_pipeline_v3 import from_snapshot
from backend.app.services.quality_v3 import assess
from backend.app.services.multisource_v3 import FULL
from .baseline32 import DIGEST
from .dataset import group, sha
from .splits import PARTS


def read(path):
    seen = set()
    with path.open(encoding="utf8") as stream:
        for number, line in enumerate(stream, 1):
            obj = json.loads(line)
            label = obj.pop("label", None)
            evidence = obj.pop("evidence", None)
            if type(label) is not int or label not in (0,1) or not isinstance(evidence,str) or not evidence.strip():
                raise ValueError(f"Dòng {number} thiếu nhãn hoặc căn cứ xác nhận")
            domain = group(obj["url"])
            if domain in seen:
                raise ValueError(f"Trùng miền ở dòng {number}")
            seen.add(domain)
            yield domain, label, from_snapshot(**obj)


def build(path, out):
    rows = []
    for domain, label, row in read(path):
        if "main" not in assess(row)["eligible"] or any(v is None for v in row.full.values()):
            raise ValueError("Tập huấn luyện đồng thời yêu cầu đầy đủ 66 giá trị và lịch sử chuyển hướng")
        rows.append(dict(row.full, label=label, domain_id=domain, utc=pd.Timestamp(row.quality["utc"])))
    if not rows:
        raise ValueError("Tập rỗng")
    data = pd.DataFrame(rows).sort_values("utc", kind="stable").reset_index(drop=True)
    # Giữ cả đợt có cùng thời điểm trong một tập, test chỉ gồm quan sát sau cùng.
    pct = (data.utc.rank(method="min")-1)/len(data)
    data["split"] = pd.cut(pct, [0,.70,.80,.85,.90,1], labels=PARTS, right=False)
    if not data.groupby("split", observed=False).label.nunique().eq(2).all():
        raise ValueError("Cần đủ hai lớp trong cả năm phân vùng theo thời gian")
    data[list(FULL)].agg(["count","min","max"]).T.to_csv(out/"observed66.csv", index_label="feature")
    data.groupby(["split","label"], observed=True).size().to_csv(out/"coverage.csv", header=["rows"])
    (out/"source.json").write_text(json.dumps(dict(historical=False, sha256=sha(path),
        rows=len(data), overlap_domains=0, schema_sha256=DIGEST), indent=2)+"\n")
    return data
