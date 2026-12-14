"""Lược đồ 66 thuộc tính và phép chiếu dùng chung cho nghiên cứu V3.2."""
from hashlib import sha256
import json
import re

from . import html_features_v3 as html, rdap_dns_v3 as net
from .url_feature_extractor import URL_FEATURE_COLUMNS


VERSION = "3.2.0"
URL = tuple(URL_FEATURE_COLUMNS)
HTML = html.COLUMNS
NETWORK = net.COLUMNS
FULL = URL + HTML + NETWORK
assert len(set(FULL)) == len(FULL) == 66

# PhiUSIIL không có đường dẫn con trong lớp hợp pháp. Ngăn mô hình học quy tắc này.
HOST = ("DomainLength", "IsDomainIP", "TLDLength", "NoOfSubDomain")
OMIT = {"NoOfExternalRef", "NoOfSelfRef", "NoOfEmptyRef", "NoOfURLRedirect", "NoOfSelfRedirect"}
PAGE = tuple(c for c in html.CANDIDATES if c not in OMIT)
NET = net.CANDIDATES
PROFILES = {"main": HOST + PAGE + NET, "network": HOST + NET,
            "page": HOST + PAGE}
# Các gói đã huấn luyện mang mã băm gốc, bao gồm cả đối chứng ngoại tuyến.
DIGEST = "caff5ebb8e44bd33c731d589f79350fa6b642ced3ca7cd06fd0f91a5d61b2b8c"
SERVING_DIGEST = sha256(json.dumps([VERSION, PROFILES], separators=(",", ":")).encode()).hexdigest()
if SERVING_DIGEST != "6373718a9762b85e53c8adba6c39936a1588ba09d1dd54951c3cc7146b722563":
    raise RuntimeError("Lược đồ phục vụ V3.2 đã thay đổi")


def continuation(url):
    """Công thức thay thế chỉ dùng để kiểm tra, không đưa vào mô hình."""
    text = re.sub(r"^https?://", "", url.strip(), flags=re.I).rstrip("/")
    runs = (r"[a-zA-Z]+", r"[0-9]+", r"[^a-zA-Z0-9]+")
    return sum(max(map(len, re.findall(p, text)), default=0) for p in runs) / max(len(text), 1)


def full_vector(url, lexical, page, network):
    values = dict(lexical, CharContinuationRate=continuation(url)) | page | network
    return {k: values[k] for k in FULL}


def has_network(values):
    # Không coi phản hồi lỗi hoặc bản ghi không có dữ liệu là địa chỉ IP.
    return values.get("DomainAgeDays") is not None or any(
        (values.get(k) or 0) > 0 for k in ("NumberOfIPv4", "NumberOfIPv6"))


def project(values, names):
    return {name: values[name] for name in names}
