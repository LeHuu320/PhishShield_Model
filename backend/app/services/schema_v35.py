"""V3.5 chọn các nhóm theo dữ liệu quan sát tại thời điểm tải."""
from .multisource_v3 import HOST, PAGE, PAGE_ONLY, NET

VERSION = "3.5.0"
REDUCED_URL = tuple(k for k in HOST if k != "NoOfSubDomain")
RDAP = tuple(k for k in NET[:7] if k != "DomainUpdatedAgeDays")
URL = HOST
DNS = NET[7:]
REDUCED_DNS = ("NumberOfIPv4", "NumberOfIPv6")
REDUCED = {
    "main": REDUCED_URL + PAGE + RDAP + REDUCED_DNS,
    "network": REDUCED_URL + RDAP + REDUCED_DNS,
    "page": REDUCED_URL + PAGE_ONLY,
}
PROFILES = {
    "main": URL + PAGE + RDAP + DNS,
    "network": URL + RDAP + DNS,
    "page": REDUCED_URL + PAGE_ONLY,
}
# Khi chỉ thu được khung ứng dụng, sự vắng mặt chưa chứng minh giá trị là 0.
UNCERTAIN = tuple(k for k in PAGE if k not in ("NoOfJS", "NoOfCSS"))


def observed(row):
    values = row.features.copy()
    if row.quality.get("limited_content"):
        for key in UNCERTAIN:
            if values[key] == 0:
                values[key] = None
    return values
