"""Thu thập dữ liệu cho một URL công khai do người dùng nhập. Không dùng khi huấn luyện."""
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import datetime, timezone
from ipaddress import ip_address
import json
import re
import zlib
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
COLLECTION_SECONDS = 15.0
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


class CollectionError(Exception):
    """Chỉ chứa mã lỗi nội bộ, không chứa URL hoặc dữ liệu phản hồi."""


def read_body(response, limit, deadline):
    encoding = response.headers.get("Content-Encoding", "identity").strip().lower()
    if encoding not in ("identity", "gzip", "deflate"):
        raise CollectionError("unsupported_encoding")
    decoder = None if encoding == "identity" else zlib.decompressobj(
        zlib.MAX_WBITS + 16 if encoding == "gzip" else zlib.MAX_WBITS)
    raw = bytearray()
    received = 0
    for chunk in response.stream(16384, decode_content=False):
        if monotonic() >= deadline:
            raise CollectionError("timeout")
        received += len(chunk)
        if received > limit:
            raise CollectionError("too_large")
        try:
            raw.extend(decoder.decompress(chunk, limit + 1 - len(raw)) if decoder else chunk)
        except zlib.error:
            raise CollectionError("invalid_encoding") from None
        if len(raw) > limit:
            raise CollectionError("too_large")
    if decoder and (not decoder.eof or decoder.unused_data):
        raise CollectionError("invalid_encoding")
    return raw


def get(url, deadline, rdap=False, *, script=False):
    try:
        return _fetch(url, deadline, rdap, script)
    except CollectionError:
        if rdap or script:
            return None
        raise


def _fetch(url, deadline, rdap, script):
    """Chỉ GET HTTPS, ghim IP công khai, giữ SNI và kiểm tra chứng thư ở từng bước."""
    first_domain = public_name(url)[1]
    history = []
    for _ in range(3):
        host, domain = public_name(url)
        parsed = urlsplit(url)
        if parsed.scheme != "https" or (not rdap and domain != first_domain):
            raise CollectionError("redirect_blocked")
        if monotonic() >= deadline:
            raise CollectionError("timeout")
        answer = resolve(host, "A")
        if isinstance(answer, (TimeoutError, dns.exception.Timeout)):
            raise CollectionError("dns_timeout")
        if isinstance(answer, dns.resolver.NXDOMAIN):
            raise CollectionError("dns_not_found")
        ips = addresses(answer)
        if not ips:
            raise CollectionError("dns_error")
        if any(not ip.is_global or ip.is_multicast or ip.version != 4 for ip in ips):
            raise CollectionError("blocked_address")
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise CollectionError("timeout")
        timeout = urllib3.Timeout(total=remaining,
                                  connect=2.0 if rdap or script else HTML_CONNECT_SECONDS,
                                  read=2.0 if rdap or script else HTML_READ_SECONDS)
        path = urlunsplit(("", "", parsed.path or "/", parsed.query, ""))
        with urllib3.HTTPSConnectionPool(str(ips[0]), port=443, server_hostname=host,
                assert_hostname=host, cert_reqs="CERT_REQUIRED", ca_certs=certifi.where()) as pool:
            response = pool.urlopen("GET", path, headers={"Host": host, "Accept-Encoding": "identity" if rdap or script else "gzip, deflate",
                "User-Agent": "PhishShield/3.3"}, redirect=False, retries=False,
                preload_content=False, timeout=timeout)
            try:
                if response.status in (301, 302, 303, 307, 308):
                    if script or not response.headers.get("Location"):
                        raise CollectionError("redirect_blocked")
                    target = urljoin(url, response.headers["Location"])
                    history.append([url, target])
                    url = target
                    continue
                media = response.headers.get("Content-Type", "").split(";")[0].strip().lower()
                if response.status != 200:
                    raise CollectionError(f"http_{response.status}")
                if script and media not in ("text/javascript", "application/javascript", "application/ecmascript",
                                            "text/ecmascript", "application/x-javascript"):
                    return None
                if not script and not rdap and media not in ("text/html", "application/xhtml+xml"):
                    raise CollectionError("not_html")
                limit = dom_render.MAX_SCRIPT if script else MAX_RDAP if rdap else MAX_HTML
                raw = read_body(response, limit, deadline)
                if rdap:
                    return json.loads(raw)
                body = raw.decode("utf8", "replace")
                if script:
                    return body
                if re.search(r"<title[^>]*>\s*(just a moment|access denied|attention required|captcha)", body, re.I):
                    raise CollectionError("challenge")
                return dict(body=body, status=200, content_type=media, history=history, final_url=url,
                            csp=response.headers.get("Content-Security-Policy"))
            finally:
                response.close()
    raise CollectionError("redirect_limit")


def fetch_page(url, deadline):
    """Chỉ thử lại một lần khi lỗi truyền tạm thời, không đặt lại thời hạn."""
    for attempt in (1, 2):
        try:
            return get(url, deadline), None, attempt
        except CollectionError as error:
            return None, str(error), attempt
        except urllib3.exceptions.SSLError:
            return None, "tls_error", attempt
        except (urllib3.exceptions.NewConnectionError, urllib3.exceptions.ProtocolError,
                ConnectionError):
            reason = "connection_error"
        except (TimeoutError, urllib3.exceptions.TimeoutError):
            reason = "timeout"
        except (urllib3.exceptions.HTTPError, OSError, ValueError):
            return None, "fetch_error", attempt
        if attempt == 2 or deadline - monotonic() < 1:
            return None, reason, attempt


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
        jobs["page"] = _POOL.submit(fetch_page, raw, deadline)
    done, pending = wait(jobs.values(), timeout=max(0, deadline - monotonic()))
    for future in pending:
        future.cancel()
    answers = {k: f.result() for k, f in jobs.items() if f in done and f.exception() is None}
    records = {k: dns_record(answers.get(k)) for k in RECORDS}
    page, reason, attempts = answers.get("page", (None, "fetch_error", None))
    if "page" not in jobs:
        reason, attempts = "https_required", 0
    elif jobs["page"] in pending:
        reason = "timeout"
    row = combine_sources(raw, utc, page, answers.get("rdap"), records)
    if reason:
        row.quality["html_status"] = reason
    elif row.quality["html_status"] == "not_observed":
        row.quality["html_status"] = "parse_error" if page else "fetch_error"
    row = enrich(row, raw, utc, page, answers.get("rdap"), records)
    row.quality["html_attempts"] = attempts
    return row


def predict_public(url):
    row = observe_public(url)
    result = predict_row(row)
    result["collection"] = {"limited_content": row.quality["limited_content"],
                            "html": row.quality["html_status"], "rdap": row.quality["rdap_status"],
                            "dns": row.quality["dns_status"]}
    result["collection"].update(html_attempts=row.quality.get("html_attempts"),
                                render=row.quality.get("render","not_needed"),
                                render_ms=row.quality.get("render_ms",0))
    return result
