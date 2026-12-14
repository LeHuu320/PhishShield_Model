"""Hồ sơ URL V3.1. Tách cấu trúc tên miền khỏi nội dung đường dẫn."""
from collections import Counter
import hashlib
import math
import re
from urllib.parse import urlsplit, unquote

from backend.app.services.url_features_v3 import COLUMNS, _PSL, extract_url_features_v3

VERSION = "3.1.0"
LABELS = {
    "SiteLength": "Độ dài tên miền chính", "SiteDigits": "Chữ số trong tên miền chính",
    "SiteHyphens": "Gạch nối trong tên miền chính", "SiteEntropy": "Entropy tên miền chính",
    "HostDigits": "Chữ số trong hostname", "HostHyphens": "Gạch nối trong hostname",
    "HostLongest": "Độ dài nhãn miền lớn nhất", "HostIDN": "Tên miền quốc tế",
    "HostAuth": "Thông tin người dùng trong URL", "HostPort": "Cổng tùy chỉnh",
    "PathDepth": "Số đoạn đường dẫn", "PathLongest": "Độ dài đoạn lớn nhất",
    "PathWords": "Số từ trên đường dẫn", "QueryLength": "Độ dài chuỗi truy vấn",
    "PathDash": "Gạch nối trên đường dẫn", "PathDots": "Dấu chấm trên đường dẫn",
    "PathUpper": "Chữ hoa trên đường dẫn", "PathDigits": "Chữ số trên đường dẫn",
    "HostTerms": "Từ khóa tài khoản trong hostname", "PathTerms": "Từ khóa tài khoản trong đường dẫn",
    "NestedURL": "Địa chỉ lồng nhau", "PathFile": "Đuôi tệp động",
}
FIELDS = tuple(c for c in COLUMNS if c != "IsHTTPS") + tuple(LABELS)
DIGEST = hashlib.sha256((VERSION + "|" + "|".join(FIELDS)).encode()).hexdigest()
_TERMS = re.compile(r"login|signin|verif|secure|account|password|confirm|update|wallet|auth|support", re.I)


def extra(url):
    raw = url.strip()
    u = urlsplit(raw if re.match(r"^https?://", raw, re.I) else "http://" + raw)
    host = u.hostname.rstrip(".").encode("idna").decode("ascii").lower()
    parts = _PSL(host)
    site = parts.domain if parts.suffix else host
    if parts.domain and parts.suffix and host.startswith("www.") and parts.subdomain:
        host = host[4:]
    freq = [n/len(site) for n in Counter(site).values()]
    path = unquote(u.path)
    segments = [s for s in path.split("/") if s]
    tail = path + "?" + unquote(u.query) + "#" + unquote(u.fragment)
    return dict(zip(LABELS, (
        len(site), sum(map(str.isdigit, site)), site.count("-"), -sum(p*math.log2(p) for p in freq),
        sum(map(str.isdigit, host)), host.count("-"), max(map(len, host.split("."))),
        int("xn--" in host), int(u.username is not None),
        int(u.port is not None and u.port != (443 if u.scheme == "https" else 80)),
        len(segments), max(map(len, segments), default=0), len(re.findall("[a-zA-Z]+", path)),
        len(u.query), path.count("-"), path.count("."), sum(map(str.isupper, path)),
        sum(map(str.isdigit, path)), len(_TERMS.findall(host)), len(_TERMS.findall(tail)),
        int("://" in tail), int(path.lower().endswith((".php", ".asp", ".aspx", ".jsp"))),
    ), strict=True))


def extract(url):
    # Chuẩn hóa giao thức trước khi tính độ dài và các tỷ lệ để tránh học nguồn dữ liệu.
    raw = url.strip()
    if not re.match(r"^https?://", raw, re.I):
        raw = "http://" + raw
    u = urlsplit(raw)
    authority = u.netloc
    if u.port == (443 if u.scheme == "https" else 80):
        authority = authority.rsplit(":", 1)[0]
    tail = raw[len(u.scheme) + 3 + len(u.netloc):]
    base = extract_url_features_v3("https://" + authority + tail)
    del base["IsHTTPS"]
    return base | extra(raw)


def load_baseline():
    """Chỉ dùng để tái lập đối chứng V3.1 ngoại tuyến."""
    import json
    import joblib
    from .dataset import ROOT, sha
    folder = ROOT / "results/v31"
    path = folder / "baseline/url.joblib"
    if sha(path) != json.loads((folder / "training.json").read_text(encoding="utf8"))["sha256"]:
        raise ValueError("Sai mã băm đối chứng V3.1")
    return joblib.load(path)
