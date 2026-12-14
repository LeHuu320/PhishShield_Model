"""Chuyển quan sát RDAP/DNS tại một thời điểm thành vector V3, không gọi mạng."""
from dataclasses import dataclass
from datetime import datetime, timezone
import ipaddress
from urllib.parse import urlsplit

import dns.exception
import dns.resolver
import tldextract

from .phishshield_feature_extractor import RDAP_DNS_FEATURE_COLUMNS

COLUMNS = tuple(RDAP_DNS_FEATURE_COLUMNS)
DIAGNOSTICS = ("RDAPSuccess", "DNSSuccess", "HasMXRecord", "HasTXTRecord", "HasCNAME")
CANDIDATES = tuple(c for c in COLUMNS if c not in DIAGNOSTICS)
RECORDS = {
    "A": ("NumberOfIPv4", None), "AAAA": ("NumberOfIPv6", None),
    "NS": ("DNSNameServerCount", None), "MX": ("MXRecordCount", "HasMXRecord"),
    "TXT": ("TXTRecordCount", "HasTXTRecord"), "CNAME": ("CNAMERecordCount", "HasCNAME"),
}
_PSL = tldextract.TLDExtract(suffix_list_urls=(), cache_dir=None,
                             include_psl_private_domains=False)


@dataclass(frozen=True)
class Observation:
    utc: str
    rdap_status: str
    dns_status: dict[str, str]
    features: dict[str, int | float | None]


def _name(value):
    return value.strip().rstrip(".").encode("idna").decode("ascii").lower()


def identities(url):
    """Trả về hostname DNS và miền đăng ký RDAP. Không tự bỏ www."""
    parsed = urlsplit(url if "://" in url else "http://" + url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("Cần hostname HTTP(S)")
    host = parsed.hostname.rstrip(".")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        host = _name(host)
        if not host or any(c.isspace() for c in host):
            raise ValueError("Hostname không hợp lệ")
        return host, _PSL(host).top_domain_under_registry_suffix or None
    return None, None


def _utc(value):
    if not isinstance(value, (datetime, str)):
        raise ValueError("Sai kiểu thời điểm")
    dt = datetime.fromisoformat(value) if isinstance(value, str) else value
    if not isinstance(dt, datetime) or dt.utcoffset() is None:
        raise ValueError("Cần thời điểm có múi giờ")
    return dt.astimezone(timezone.utc)


def _event_dates(payload, now):
    dates = {"registration": [], "last changed": [], "expiration": []}
    events = payload.get("events")
    for event in events if isinstance(events, list) else []:
        if not isinstance(event, dict):
            continue
        action = str(event.get("eventAction")).strip().casefold()
        if not isinstance(action, str):
            continue
        if action == "expiry":
            action = "expiration"
        if action not in dates:
            continue
        try:
            date = _utc(event.get("eventDate"))
        except (ValueError, OverflowError):
            continue
        if action == "expiration" or date <= now:
            dates[action].append(date)
    start = min(dates["registration"], default=None)
    change = max(dates["last changed"], default=None)
    end = max(dates["expiration"], default=None)
    return {
        "DomainAgeDays": (now - start).days if start else None,
        "DomainUpdatedAgeDays": (now - change).days if change and (not start or change >= start) else None,
        "DomainExpirationDays": (end - now).days if end and (not start or end >= start) else None,
    }


def _unique(items, key=None):
    if not isinstance(items, list):
        return None
    names = set()
    for item in items:
        if key:
            item = item.get(key) if isinstance(item, dict) else None
        if isinstance(item, str) and item.strip():
            try:
                names.add(_name(item) if key else item.strip().casefold())
            except UnicodeError:
                continue
    names.discard("")
    return len(names) if names or not items else None


def _rdap(domain, payload, now, values):
    if not domain:
        return "not_applicable"
    if payload is None:
        return "unavailable"
    if not isinstance(payload, dict) or payload.get("objectClassName") != "domain":
        return "invalid"
    name = payload.get("ldhName") or payload.get("unicodeName")
    try:
        if not isinstance(name, str) or _name(name) != domain:
            return "domain_mismatch"
    except UnicodeError:
        return "invalid"
    values.update(_event_dates(payload, now))
    entities = payload.get("entities")
    if isinstance(entities, list):
        roles = [e["roles"] for e in entities if isinstance(e, dict) and isinstance(e.get("roles"), list)]
        if not entities or roles:
            values["HasRegistrar"] = int(any(str(role).casefold() == "registrar"
                                             for group in roles for role in group))
    values["RDAPNameServerCount"] = _unique(payload.get("nameservers"), "ldhName")
    values["DomainStatusCount"] = _unique(payload.get("status"))
    secure = payload.get("secureDNS")
    if isinstance(secure, dict) and isinstance(secure.get("delegationSigned"), bool):
        values["HasDNSSEC"] = int(secure["delegationSigned"])
    return "ok"


def dns_record(result):
    """Adapter từ câu trả lời hoặc ngoại lệ dnspython, không lưu nội dung bản ghi."""
    for error, status in [(dns.resolver.NoAnswer, "no_data"), (dns.resolver.NXDOMAIN, "nxdomain"),
                          (dns.resolver.NoNameservers, "no_nameservers"), ((dns.exception.Timeout, TimeoutError), "timeout")]:
        if isinstance(result, error):
            return {"status": status}
    if isinstance(result, Exception):
        return {"status": "error"}
    if result is None:
        return {"status": "not_observed"}
    if result.rrset is None or not len(result):
        return {"status": "no_data"}
    return {"status": "ok", "count": len(result), "ttl": result.rrset.ttl}


def _record(record):
    if not isinstance(record, dict):
        return "invalid", None, None
    status = record.get("status")
    if status == "no_data":
        if record.get("count") not in (None, 0) or record.get("ttl") is not None:
            return "invalid", None, None
        return status, 0, None
    if status in ("nxdomain", "no_nameservers", "timeout", "error", "not_observed", "not_applicable"):
        return status, None, None
    count, ttl = record.get("count"), record.get("ttl")
    if status != "ok" or type(count) is not int or count <= 0:
        return "invalid", None, None
    return status, count, ttl if type(ttl) is int and ttl >= 0 else None


def extract_rdap_dns_v3(url, utc, rdap=None, records=None):
    """Dùng cùng hàm cho Backend và dữ liệu lưu. Không dùng thời gian hệ thống."""
    if records is not None and (not isinstance(records, dict) or set(records) - RECORDS.keys()):
        raise ValueError("Sai nhóm bản ghi DNS")
    now = _utc(utc)
    host, domain = identities(url)
    values = dict.fromkeys(COLUMNS)
    rdap_status = _rdap(domain, rdap, now, values)
    values["RDAPSuccess"] = int(rdap_status == "ok")
    statuses, ttls = {}, []
    for kind, (column, flag) in RECORDS.items():
        record = (records or {}).get(kind, {"status": "not_observed"}) if host else {"status": "not_applicable"}
        status, count, ttl = _record(record)
        statuses[kind] = status
        values[column] = count
        if flag and count is not None:
            values[flag] = int(count > 0)
        if ttl is not None:
            ttls.append(ttl)
    values["AverageTTL"] = sum(ttls) / len(ttls) if ttls else None
    values["DNSSuccess"] = int(any(s in ("ok", "no_data") for s in statuses.values()))
    return Observation(now.isoformat(), rdap_status, statuses, values)


def from_responses(url, utc, rdap, answers):
    """Chuyển các kết quả đã có ở Backend sang đúng định dạng huấn luyện."""
    records = {kind: dns_record(reply) for kind, reply in answers.items()}
    return extract_rdap_dns_v3(url, utc, rdap, records)
