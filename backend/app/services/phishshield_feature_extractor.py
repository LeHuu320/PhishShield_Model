"""PhishShield AI - Module tong hop trich xuat 66 dac trung.

Can dat file nay cung thu muc voi:
- url_feature_extractor.py
- html_dom_feature_extractor.py

Phu thuoc: requests, beautifulsoup4, dnspython, tldextract.
Khong tai/huan luyen lai mo hinh.
"""
from __future__ import annotations

import ipaddress
import socket
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlsplit

import requests
import dns.resolver
import dns.exception
import tldextract

try:
    from .url_feature_extractor import URL_FEATURE_COLUMNS, extract_url_features
    from .html_dom_feature_extractor import HTML_FEATURE_COLUMNS, extract_html_dom_features
except ImportError:
    from url_feature_extractor import URL_FEATURE_COLUMNS, extract_url_features
    from html_dom_feature_extractor import HTML_FEATURE_COLUMNS, extract_html_dom_features


RDAP_DNS_FEATURE_COLUMNS = [
    "DomainAgeDays", "DomainUpdatedAgeDays", "DomainExpirationDays",
    "HasRegistrar", "RDAPNameServerCount", "DomainStatusCount",
    "HasDNSSEC", "RDAPSuccess", "NumberOfIPv4", "NumberOfIPv6",
    "DNSNameServerCount", "HasMXRecord", "MXRecordCount",
    "HasTXTRecord", "TXTRecordCount", "HasCNAME", "CNAMERecordCount",
    "AverageTTL", "DNSSuccess",
]
ALL_FEATURE_COLUMNS = (
    URL_FEATURE_COLUMNS + HTML_FEATURE_COLUMNS + RDAP_DNS_FEATURE_COLUMNS
)
assert len(URL_FEATURE_COLUMNS) == 19
assert len(HTML_FEATURE_COLUMNS) == 28
assert len(RDAP_DNS_FEATURE_COLUMNS) == 19
assert len(ALL_FEATURE_COLUMNS) == 66
assert len(set(ALL_FEATURE_COLUMNS)) == 66

DEFAULT_TIMEOUT = 8
DEFAULT_MAX_REDIRECTS = 5
DEFAULT_RDAP_RETRIES = 2
DEFAULT_RETRY_DELAY = 1.0
DEFAULT_USER_AGENT = "PhishShield-AI-Graduation-Research/1.0"

# Dùng PSL để lấy domain ở cấp đăng ký (ví dụ sub.example.co.uk -> example.co.uk).
_TLD_EXTRACTOR = tldextract.TLDExtract(
    include_psl_private_domains=False,
    suffix_list_urls=(),  # không tải PSL từ Internet trong lúc chạy
)


def _get_hostname(url: str) -> str:
    raw = str(url).strip()
    if not raw:
        raise ValueError("URL không được để trống.")
    parseable = raw if "://" in raw else f"http://{raw}"
    try:
        host = urlsplit(parseable).hostname
    except ValueError as exc:
        raise ValueError(f"URL không hợp lệ: {exc}") from exc
    if not host:
        raise ValueError("Không xác định được hostname từ URL.")
    return host.rstrip(".").lower()


def _registered_domain(hostname: str) -> str | None:
    try:
        ipaddress.ip_address(hostname)
        return None
    except ValueError:
        pass
    extracted = _TLD_EXTRACTOR(hostname)
    registered = extracted.top_domain_under_registry_suffix
    if not registered:
        return None
    try:
        return registered.encode("idna").decode("ascii")
    except UnicodeError:
        return None


def _parse_rdap_datetime(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        text = str(value).replace("Z", "+00:00")
        dt = datetime.fromisoformat(text)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except (TypeError, ValueError):
        return None


def query_rdap(hostname: str, timeout: float = DEFAULT_TIMEOUT,
               retries: int = DEFAULT_RDAP_RETRIES) -> dict | None:
    registered = _registered_domain(hostname)
    if not registered:
        return None
    endpoint = f"https://rdap.org/domain/{registered}"
    headers = {"User-Agent": DEFAULT_USER_AGENT, "Accept": "application/rdap+json"}
    for attempt in range(1, retries + 1):
        try:
            response = requests.get(endpoint, headers=headers, timeout=timeout)
            if response.status_code == 200:
                payload = response.json()
                return payload if isinstance(payload, dict) else None
            if response.status_code == 404:
                return None
            if response.status_code == 429 or 500 <= response.status_code < 600:
                if attempt < retries:
                    import time
                    time.sleep(DEFAULT_RETRY_DELAY * attempt)
                    continue
            return None
        except requests.RequestException:
            if attempt < retries:
                import time
                time.sleep(DEFAULT_RETRY_DELAY * attempt)
        except (ValueError, TypeError):
            return None
    return None


def extract_rdap_features(data: dict | None) -> dict:
    result = {
        "DomainAgeDays": None,
        "DomainUpdatedAgeDays": None,
        "DomainExpirationDays": None,
        "HasRegistrar": 0,
        "RDAPNameServerCount": 0,
        "DomainStatusCount": 0,
        "HasDNSSEC": 0,
        "RDAPSuccess": 0,
    }
    if not isinstance(data, dict):
        return result

    result["RDAPSuccess"] = 1
    now = datetime.now(timezone.utc)
    dates = {"registration": None, "updated": None, "expiration": None}
    for event in data.get("events", []) or []:
        if not isinstance(event, dict):
            continue
        action = str(event.get("eventAction", "")).lower()
        dt = _parse_rdap_datetime(event.get("eventDate"))
        if dt is None:
            continue
        if action == "registration" and dates["registration"] is None:
            dates["registration"] = dt
        elif action in ("last changed", "last update of rdap database") and dates["updated"] is None:
            dates["updated"] = dt
        elif action in ("expiration", "expiry") and dates["expiration"] is None:
            dates["expiration"] = dt

    if dates["registration"] is not None:
        result["DomainAgeDays"] = (now - dates["registration"]).days
    if dates["updated"] is not None:
        result["DomainUpdatedAgeDays"] = (now - dates["updated"]).days
    if dates["expiration"] is not None:
        result["DomainExpirationDays"] = (dates["expiration"] - now).days

    for entity in data.get("entities", []) or []:
        if isinstance(entity, dict) and "registrar" in [
            str(role).lower() for role in (entity.get("roles", []) or [])
        ]:
            result["HasRegistrar"] = 1
            break

    result["RDAPNameServerCount"] = len(data.get("nameservers", []) or [])
    result["DomainStatusCount"] = len(data.get("status", []) or [])
    secure_dns = data.get("secureDNS")
    if isinstance(secure_dns, dict) and secure_dns.get("delegationSigned") is True:
        result["HasDNSSEC"] = 1
    return result


def _resolve_dns_record(resolver, hostname: str, record_type: str):
    try:
        answer = resolver.resolve(hostname, record_type)
        count = len(answer)
        ttl = answer.rrset.ttl if answer.rrset is not None else None
        return count, ttl, True
    except dns.resolver.NoAnswer:
        # No existe ese tipo de registro, pero la consulta DNS respondió.
        return 0, None, True
    except (dns.resolver.NXDOMAIN, dns.resolver.NoNameservers,
            dns.exception.Timeout, dns.resolver.NoNameservers):
        return 0, None, False
    except Exception:
        return 0, None, False


def query_dns_features(hostname: str, timeout: float = DEFAULT_TIMEOUT) -> dict:
    result = {
        "NumberOfIPv4": 0, "NumberOfIPv6": 0, "DNSNameServerCount": 0,
        "HasMXRecord": 0, "MXRecordCount": 0,
        "HasTXTRecord": 0, "TXTRecordCount": 0,
        "HasCNAME": 0, "CNAMERecordCount": 0,
        "AverageTTL": None, "DNSSuccess": 0,
    }
    # Không truy vấn DNS cho IP literal.
    try:
        ipaddress.ip_address(hostname)
        return result
    except ValueError:
        pass

    resolver = dns.resolver.Resolver()
    resolver.timeout = timeout
    resolver.lifetime = timeout
    ttl_values = []
    successful_queries = 0

    mapping = [
        ("A", "NumberOfIPv4", None),
        ("AAAA", "NumberOfIPv6", None),
        ("NS", "DNSNameServerCount", None),
        ("MX", "MXRecordCount", "HasMXRecord"),
        ("TXT", "TXTRecordCount", "HasTXTRecord"),
        ("CNAME", "CNAMERecordCount", "HasCNAME"),
    ]
    for record_type, count_key, flag_key in mapping:
        count, ttl, success = _resolve_dns_record(resolver, hostname, record_type)
        result[count_key] = count
        if flag_key:
            result[flag_key] = int(count > 0)
        if success:
            successful_queries += 1
        if ttl is not None:
            ttl_values.append(ttl)

    if ttl_values:
        result["AverageTTL"] = sum(ttl_values) / len(ttl_values)
    result["DNSSuccess"] = int(successful_queries > 0)
    return result


def extract_rdap_dns_features(hostname: str, timeout: float = DEFAULT_TIMEOUT) -> dict:
    """Trích xuất 19 đặc trưng RDAP/DNS; lỗi mạng không làm dừng toàn bộ luồng."""
    try:
        rdap = extract_rdap_features(query_rdap(hostname, timeout=timeout))
    except Exception:
        rdap = extract_rdap_features(None)
    try:
        dns_features = query_dns_features(hostname, timeout=timeout)
    except Exception:
        dns_features = query_dns_features_result_on_error()
    return {**rdap, **dns_features}


def query_dns_features_result_on_error() -> dict:
    return {
        "NumberOfIPv4": 0, "NumberOfIPv6": 0, "DNSNameServerCount": 0,
        "HasMXRecord": 0, "MXRecordCount": 0,
        "HasTXTRecord": 0, "TXTRecordCount": 0,
        "HasCNAME": 0, "CNAMERecordCount": 0,
        "AverageTTL": None, "DNSSuccess": 0,
    }


def extract_all_features(url: str, timeout: float = DEFAULT_TIMEOUT,
                         max_redirects: int = DEFAULT_MAX_REDIRECTS,
                         include_network_features: bool = True) -> dict:
    """Trả về dict 66 đặc trưng theo đúng thứ tự model.

    include_network_features=False chỉ dùng khi kiểm thử/offline; 19 trường
    RDAP/DNS sẽ mang giá trị None để pipeline impute, không phải kết quả thu thập.
    """
    hostname = _get_hostname(url)
    url_features = extract_url_features(url)
    html_features = extract_html_dom_features(
        url, timeout=timeout, max_redirects=max_redirects
    )
    if include_network_features:
        rdap_dns_features = extract_rdap_dns_features(hostname, timeout=timeout)
    else:
        rdap_dns_features = {name: None for name in RDAP_DNS_FEATURE_COLUMNS}

    merged = {**url_features, **html_features, **rdap_dns_features}
    missing = [name for name in ALL_FEATURE_COLUMNS if name not in merged]
    extra = [name for name in merged if name not in ALL_FEATURE_COLUMNS]
    if missing or extra:
        raise RuntimeError(f"Sai schema đặc trưng. Thiếu={missing}; thừa={extra}")
    return {name: merged[name] for name in ALL_FEATURE_COLUMNS}


def extract_all_feature_list(url: str, timeout: float = DEFAULT_TIMEOUT,
                             max_redirects: int = DEFAULT_MAX_REDIRECTS,
                             include_network_features: bool = True) -> list:
    """Trả về vector 66 giá trị theo đúng thứ tự ALL_FEATURE_COLUMNS."""
    features = extract_all_features(
        url, timeout=timeout, max_redirects=max_redirects,
        include_network_features=include_network_features
    )
    return [features[name] for name in ALL_FEATURE_COLUMNS]
