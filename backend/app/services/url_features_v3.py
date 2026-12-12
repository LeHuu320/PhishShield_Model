"""Biểu diễn URL dùng chung cho nghiên cứu V3. Không dùng để gửi yêu cầu HTTP."""
import ipaddress
import re
from urllib.parse import urlsplit

import tldextract

from .url_feature_extractor import URL_FEATURE_COLUMNS

COLUMNS = tuple(c for c in URL_FEATURE_COLUMNS if c != "CharContinuationRate")
_PSL = tldextract.TLDExtract(suffix_list_urls=(), cache_dir=None,
                             include_psl_private_domains=False)
_ENCODED = re.compile(r"%[0-9A-Fa-f]{2}")


def _host_parts(host):
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        host = host.encode("idna").decode("ascii").lower()
        parts = _PSL(host)
        if not parts.suffix or not parts.domain:
            return host, 0, 0, 0
        labels = parts.subdomain.split(".") if parts.subdomain else []
        if labels and labels[0] == "www":
            host = host[4:]
            labels.pop(0)
        return host, 0, len(parts.suffix), len(labels)
    return str(ip), 1, 0, 0


def extract_url_features_v3(url: str) -> dict[str, int | float]:
    """Tính 18 cột từ URL ban đầu, không phụ thuộc nhãn, DNS hay chuyển hướng."""
    if not isinstance(url, str):
        raise TypeError("URL phải là chuỗi")
    raw = url.strip()
    if not raw or any(c.isspace() or ord(c) < 32 for c in raw):
        raise ValueError("URL rỗng hoặc có khoảng trắng/ký tự điều khiển")
    if not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", raw):
        raw = "http://" + raw
    parsed = urlsplit(raw)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("Cần hostname HTTP(S)")
    hostname = parsed.hostname.removesuffix(".")
    if not hostname or hostname.endswith(".") or "\\" in hostname:
        raise ValueError("Hostname không hợp lệ")
    host, is_ip, suffix_len, depth = _host_parts(hostname)
    user, at, _ = parsed.netloc.rpartition("@")
    authority = f"[{host}]" if ":" in host else host
    if parsed.port is not None and parsed.port != (443 if parsed.scheme == "https" else 80):
        authority += f":{parsed.port}"
    # Cắt theo vị trí để giữ cả ? và # rỗng, mã hóa và thứ tự tham số.
    tail = raw[len(parsed.scheme) + 3 + len(parsed.netloc):]
    if parsed.path == "/":
        tail = tail[1:]
    text = f"{parsed.scheme}://{user}{at}{authority}{tail}"
    length = len(text)
    encoded = 3 * len(_ENCODED.findall(text))
    letters = sum(c.isalpha() for c in text)
    digits = sum(c.isdigit() for c in text)
    other = sum(not (c.isalpha() or c.isdigit() or c in "=?&") for c in text)
    return {
        "URLLength": length, "DomainLength": len(host), "IsDomainIP": is_ip,
        "TLDLength": suffix_len, "NoOfSubDomain": depth,
        "HasObfuscation": int(encoded > 0), "NoOfObfuscatedChar": encoded,
        "ObfuscationRatio": encoded / length, "NoOfLettersInURL": letters,
        "LetterRatioInURL": letters / length, "NoOfDegitsInURL": digits,
        "DegitRatioInURL": digits / length, "NoOfEqualsInURL": text.count("="),
        "NoOfQMarkInURL": text.count("?"), "NoOfAmpersandInURL": text.count("&"),
        "NoOfOtherSpecialCharsInURL": other, "SpacialCharRatioInURL": other / length,
        "IsHTTPS": int(parsed.scheme == "https"),
    }
