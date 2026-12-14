"""Vector nghiên cứu V3 dùng chung. Chỉ xử lý dữ liệu có sẵn, không truy vấn mạng."""
from dataclasses import dataclass, field
from hashlib import sha256
import json
import math
from urllib.parse import urlsplit

from . import html_features_v3 as html
from . import rdap_dns_v3 as network
from .profile_v3 import extract
from .multisource_v3 import full_vector
from . import url_features_v3 as url_features

VERSION = "3.0.0"
GROUPS = {
    "url": url_features.COLUMNS,
    "html": html.CANDIDATES,
    "rdap": network.CANDIDATES[:7],
    "dns": network.CANDIDATES[7:],
}
COLUMNS = tuple(name for names in GROUPS.values() for name in names)
if tuple(map(len, GROUPS.values())) != (18, 24, 7, 7) or len(set(COLUMNS)) != 56:
    raise RuntimeError("Sai cấu trúc 56 cột V3")

RATIOS = {"ObfuscationRatio", "LetterRatioInURL", "DegitRatioInURL", "SpacialCharRatioInURL"}
FLAGS = {"IsDomainIP", "HasObfuscation", "IsHTTPS", "HasTitle", "HasFavicon", "Robots",
         "IsResponsive", "HasDescription", "HasExternalFormSubmit", "HasSocialNet",
         "HasSubmitButton", "HasHiddenFields", "HasPasswordField", "Bank", "Pay", "Crypto",
         "HasCopyrightInfo", "HasRegistrar", "HasDNSSEC"}


def _field(group, name):
    field = {"name": name, "group": group, "nullable": group != "url",
             "dtype": "float64" if name in RATIOS or name == "AverageTTL" else "int64"}
    if name != "DomainExpirationDays":
        field["min"] = 0
    if name in FLAGS or name in RATIOS:
        field["max"] = 1
    return field


FIELDS = tuple(_field(group, name) for group, names in GROUPS.items() for name in names)
SCHEMA = {"version": VERSION, "fields": list(FIELDS)}
DIGEST = sha256(json.dumps(SCHEMA, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


if DIGEST != "f0380d68d0a917d123bfc6600fd65968db1eeb8c65702d94ff7441c70054e746":
    raise RuntimeError("Schema đã thay đổi, cần kiểm tra và cập nhật phiên bản V3")


def validate(features):
    """Không tự sắp lại, ép kiểu hay điền số thiếu khi nhận vector từ bên ngoài."""
    if tuple(features) != COLUMNS:
        raise ValueError("Sai tên hoặc thứ tự cột V3")
    for field in FIELDS:
        name = field["name"]
        value = features[name]
        if value is None and field["nullable"]:
            continue
        if field["dtype"] == "int64":
            valid = type(value) is int and -(2**63) <= value < 2**63
        else:
            valid = type(value) is float and math.isfinite(value)
        if not valid or value < field.get("min", -math.inf) or value > field.get("max", math.inf):
            raise ValueError(f"Giá trị không hợp lệ ở {name}")


@dataclass(frozen=True)
class Row:
    features: dict
    quality: dict
    profile: dict = field(default_factory=dict)

    full: dict = field(default_factory=dict)

    def vector(self):
        validate(self.features)
        return tuple(self.features.values())


def _combine(url, page, net):
    values = url_features.extract_url_features_v3(url)
    full = full_vector(url, values, page.features, net.features)
    values.update({k: page.features[k] for k in html.CANDIDATES})
    values.update({k: net.features[k] for k in network.CANDIDATES})
    validate(values)
    missing = [k for k, value in values.items() if value is None]
    observed = {group: sum(values[k] is not None for k in names)
                for group, names in GROUPS.items()}
    quality = dict(version=VERSION, schema_sha256=DIGEST, utc=net.utc,
                   observed=observed, available=len(COLUMNS) - len(missing),
                   complete=not missing, missing=missing, html_status=page.status,
                   rdap_status=net.rdap_status, dns_status=net.dns_status)
    return Row(values, quality, extract(url), full)


def _root(value):
    parsed = urlsplit(value)
    return parsed._replace(path=parsed.path or "/") if parsed.hostname else None


def _page_url(url, final_url, history):
    start = url.strip()
    if "://" not in start:
        start = "http://" + start
    current = start
    for hop in history or []:
        if not isinstance(hop, (list, tuple)) or len(hop) != 2 or _root(hop[0]) != _root(current):
            raise ValueError("Chuỗi chuyển hướng không khớp URL đầu vào")
        current = hop[1]
        if not isinstance(current, str) or urlsplit(current).scheme not in ("http", "https"):
            raise ValueError("Đích chuyển hướng không hợp lệ")
    if final_url is not None and _root(final_url) != _root(current):
        raise ValueError("URL cuối không khớp lịch sử")
    return current


def from_snapshot(url, utc, *, page=None, rdap=None, records=None):
    """Nhận HTML đã giải mã và các số đo RDAP/DNS đồng thời của một mẫu."""
    if page is None:
        document = html.Observation("not_observed", dict.fromkeys(html.COLUMNS))
    else:
        final = _page_url(url, page.get("final_url"), page.get("history"))
        document = html.extract_html_features_v3(
            final, page["body"], status=page["status"], content_type=page["content_type"],
            history=page.get("history"))
    net = network.extract_rdap_dns_v3(url.strip(), utc, rdap, records)
    return _combine(url, document, net)


def from_backend(url, utc, *, response=None, history=None, final_url=None, rdap=None, answers=None):
    """Nhận phản hồi HTTP và kết quả dnspython cho nghiên cứu V3."""
    if response is None:
        document = html.Observation("not_observed", dict.fromkeys(html.COLUMNS))
    else:
        final = _page_url(url, final_url if final_url is not None else response.url, history)
        document = html.from_response(response, history, final)
    net = network.from_responses(url.strip(), utc, rdap, answers or {})
    return _combine(url, document, net)
