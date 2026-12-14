"""Thu thập dữ liệu cho một URL công khai do người dùng nhập. Không dùng khi huấn luyện."""
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import datetime, timezone
from ipaddress import ip_address
import json
import logging
import re
from time import monotonic
from urllib.parse import urljoin, urlsplit, urlunsplit

import certifi
import dns.exception
import dns.resolver
import urllib3

from . import dom_render
from .rdap_dns_v3 import RECORDS, identities, dns_record
from .feature_pipeline_v3 import from_snapshot
from .prediction_v3 import predict_row

# Giới hạn theo bước, không cộng dồn qua các lần chuyển hướng.
COLLECTION_SECONDS = 8.0
HTML_CONNECT_SECONDS = 5.0
HTML_READ_SECONDS = 7.0
MAX_HTML = 1_500_000
MAX_RDAP = 256_000
_POOL = ThreadPoolExecutor(max_workers=20, thread_name_prefix="observations")
_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")


def public_name(url):
    u = urlsplit(url)
    if (u.scheme not in ("http", "https") or u.username is not None or
            u.port not in (None, 443 if u.scheme == "https" else 80) or
            "\\" in url or any(ch.isspace() or ord(ch) < 32 for ch in url)):
        raise ValueError("Địa chỉ không hợp lệ")
    host, domain = identities(url)
    if (not domain or len(host) > 253 or not all(_LABEL.fullmatch(x) for x in host.split("."))):
        raise ValueError("Cần tên miền công khai")
    return host, domain


def resolve(host, kind):
    for lifetime in (2.0, 1.0):
        try:
            return dns.resolver.resolve(host, kind, search=False, lifetime=lifetime)
        except (TimeoutError, dns.exception.Timeout, dns.resolver.NoNameservers) as exc:
            last = exc
        except Exception as error:
            return error
    return last


def addresses(answer):
    if isinstance(answer, Exception) or answer is None:
        return []
    return [ip_address(item.address) for item in answer]


def get(url, deadline, rdap=False, *, script=False):
    """Chỉ GET HTTPS, ghim IP công khai, giữ SNI và kiểm tra chứng thư ở từng bước."""
    first_domain = public_name(url)[1]
    history = []
    for _ in range(3):
        host, domain = public_name(url)
        parsed = urlsplit(url)
        if parsed.scheme != "https" or (not rdap and domain != first_domain):
            return None
        if monotonic() >= deadline:
            return None
        ips = addresses(resolve(host, "A"))
        if not ips or any(not ip.is_global or ip.is_multicast or ip.version != 4 for ip in ips):
            return None
        remaining = deadline - monotonic()
        if remaining <= 0:
            return None
        timeout = urllib3.Timeout(total=remaining,
                                  connect=2.0 if rdap or script else HTML_CONNECT_SECONDS,
                                  read=2.0 if rdap or script else HTML_READ_SECONDS)
        path = urlunsplit(("", "", parsed.path or "/", parsed.query, ""))
        with urllib3.HTTPSConnectionPool(str(ips[0]), port=443, server_hostname=host,
                assert_hostname=host, cert_reqs="CERT_REQUIRED", ca_certs=certifi.where()) as pool:
            response = pool.urlopen("GET", path, headers={"Host": host, "Accept-Encoding": "identity",
                "User-Agent": "PhishShield/3.2"}, redirect=False, retries=False,
                preload_content=False, timeout=timeout)
            try:
                if response.status in (301, 302, 303, 307, 308):
                    if script:
                        return None
                    target = urljoin(url, response.headers["Location"])
                    history.append([url, target])
                    url = target
                    continue
                media = response.headers.get("Content-Type", "").split(";")[0].strip().lower()
                if response.status != 200 or response.headers.get("Content-Encoding", "identity") != "identity":
                    return None
                if script and media not in ("text/javascript", "application/javascript", "application/ecmascript",
                                            "text/ecmascript", "application/x-javascript"):
                    return None
                if not script and not rdap and media not in ("text/html", "application/xhtml+xml"):
                    return None
                limit = dom_render.MAX_SCRIPT if script else MAX_RDAP if rdap else MAX_HTML
                raw = bytearray()
                for chunk in response.stream(16384, decode_content=False):
                    raw.extend(chunk)
                    if len(raw) > limit or monotonic() >= deadline:
                        return None
                if rdap:
                    return json.loads(raw)
                body = raw.decode("utf8", "replace")
                if script:
                    return body
                if re.search(r"<title[^>]*>\s*(just a moment|access denied|attention required|captcha)", body, re.I):
                    return None
                return dict(body=body, status=200, content_type=media, history=history, final_url=url,
                            csp=response.headers.get("Content-Security-Policy"))
            finally:
                response.close()
    return None


def fetch_rdap(domain, deadline):
    # Một lần thử lại khi lỗi truyền tạm thời, cùng hạn chờ với các nguồn khác.
    for attempt in range(2):
        try:
            return get("https://rdap.org/domain/" + domain, deadline, True)
        except (urllib3.exceptions.HTTPError, OSError):
            if attempt or monotonic() + 1 >= deadline:
                return None


def combine_sources(raw, utc, page, rdap, records):
    # Cô lập lỗi từng nguồn. Giữ nguyên quan sát hợp lệ của các nguồn còn lại.
    errors = (ValueError, TypeError, AttributeError, RecursionError, OverflowError)
    try:
        return from_snapshot(raw, utc, page=page, rdap=rdap, records=records)
    except errors:
        for source in (dict(page=page, records=records), dict(rdap=rdap, records=records),
                       dict(records=records)):
            try:
                return from_snapshot(raw, utc, **source)
            except errors:
                continue
        return from_snapshot(raw, utc)


def enrich(row, raw, utc, page, rdap, records):
    if not page or row.quality["html_status"] != "ok" or not row.quality["limited_content"]:
        row.quality["render"] = "not_needed" if row.quality["html_status"] == "ok" else "no_html"
        return row
    started = monotonic()
    result = dom_render.render(page, get)
    status = result["status"]
    if status == "rendered":
        try:
            rendered = from_snapshot(raw, utc, page={**page, "body":result["body"]},
                                     rdap=rdap, records=records)
            if rendered.quality["html_status"] == "ok" and not rendered.quality["limited_content"]:
                row = rendered
            else:
                status = "unchanged"
        except (ValueError, TypeError, AttributeError, RecursionError, OverflowError):
            status = "failed"
    row.quality.update(render=status, render_ms=round(1000*(monotonic()-started)))
    return row


def observe_public(url):
    raw = url.strip()
    if "://" not in raw:
        raw = "https://" + raw
    host, domain = public_name(raw)
    # Từ chối đầu vào không hợp lệ trước khi thực hiện quan sát.
    utc = datetime.now(timezone.utc)
    from_snapshot(raw, utc)
    deadline = monotonic() + COLLECTION_SECONDS
    jobs = {k: _POOL.submit(resolve, host, k) for k in RECORDS}
    jobs["rdap"] = _POOL.submit(fetch_rdap, domain, deadline)
    if urlsplit(raw).scheme == "https":
        jobs["page"] = _POOL.submit(get, raw, deadline)
    done, pending = wait(jobs.values(), timeout=max(0, deadline - monotonic()))
    for future in pending:
        future.cancel()
    answers = {k: f.result() for k, f in jobs.items() if f in done and f.exception() is None}
    records = {k: dns_record(answers.get(k)) for k in RECORDS}
    row = combine_sources(raw, utc, answers.get("page"), answers.get("rdap"), records)
    page = jobs.get("page")
    if page is not None and (page in pending or isinstance(
            page.exception(), (TimeoutError, urllib3.exceptions.TimeoutError))):
        row.quality["html_status"] = "timeout"
    return enrich(row, raw, utc, answers.get("page"), answers.get("rdap"), records)


def predict_public(url, *, compare=None):
    row = observe_public(url)
    result = predict_row(row)
    result["collection"] = {"limited_content": row.quality["limited_content"],
                            "html": row.quality["html_status"], "rdap": row.quality["rdap_status"],
                            "dns": row.quality["dns_status"]}
    result["collection"].update(render=row.quality.get("render","not_needed"),
                                render_ms=row.quality.get("render_ms",0))
    if compare is not None:
        try:
            result["comparison"] = compare(row, result["configuration"])
        except Exception as error:
            logging.getLogger(__name__).warning("compare_failed type=%s", type(error).__name__)
            result["comparison"] = {"error": True}
    return result
