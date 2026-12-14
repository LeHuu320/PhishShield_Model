"""Tách chất lượng nguồn khỏi kết luận của mô hình."""
from .feature_pipeline_v3 import GROUPS, validate
from .multisource_v3 import has_network, PAGE, PAGE_ONLY


def assess(row):
    if row is None:
        return {"status": "unavailable", "groups": {}, "available": 0, "eligible": []}
    validate(row.features)
    seen = {g: sum(row.features[k] is not None for k in keys) for g, keys in GROUPS.items()}
    if seen != row.quality["observed"]:
        raise ValueError("Thống kê chất lượng không khớp")
    states = {g: "complete" if n == len(GROUPS[g]) else "partial" if n else "unavailable"
              for g, n in seen.items()}
    network = has_network(row.features)
    required = PAGE if network else PAGE_ONLY
    usable = row.quality["html_status"] == "ok" and all(row.features[k] is not None for k in required)
    role = "main" if network else "page"
    eligible = [role] if usable else []
    return dict(status="complete" if all(s == "complete" for s in states.values()) else "partial", groups=states,
                available=sum(seen.values()), eligible=eligible)
