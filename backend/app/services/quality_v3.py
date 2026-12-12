"""Tách chất lượng nguồn khỏi kết luận của mô hình."""
from .feature_pipeline_v3 import GROUPS, validate


def assess(row):
    if row is None:
        return {"status": "unavailable", "groups": {}, "available": 0, "eligible": []}
    validate(row.features)
    seen = {g: sum(row.features[k] is not None for k in keys) for g, keys in GROUPS.items()}
    if seen != row.quality["observed"]:
        raise ValueError("Thống kê chất lượng không khớp")
    states = {g: "complete" if n == len(GROUPS[g]) else "partial" if n else "unavailable"
              for g, n in seen.items()}
    eligible = ["url"]
    if states["dns"] == states["rdap"] == "complete":
        eligible.insert(0, "network")
        if states["html"] == "complete":
            eligible.insert(0, "main")
    return dict(status="complete" if "main" in eligible else "partial", groups=states,
                available=sum(seen.values()), eligible=eligible)
