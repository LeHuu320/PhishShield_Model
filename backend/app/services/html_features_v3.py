"""Đặc trưng HTML tĩnh V3. Không truy cập mạng hoặc thực thi JavaScript."""
from dataclasses import dataclass
from functools import lru_cache
import ipaddress
import re
import unicodedata
from urllib.parse import unquote, urljoin, urlsplit

from bs4 import BeautifulSoup
import tldextract

from .html_dom_feature_extractor import HTML_FEATURE_COLUMNS, KEYWORDS, SOCIAL_HOSTS

COLUMNS = tuple(HTML_FEATURE_COLUMNS)
DIAGNOSTICS = ("LineOfCode", "LargestLineLength", "DomainTitleMatchScore", "URLTitleMatchScore")
CANDIDATES = tuple(c for c in COLUMNS if c not in DIAGNOSTICS)
_PSL = tldextract.TLDExtract(suffix_list_urls=(), cache_dir=None,
                             include_psl_private_domains=False)


@dataclass(frozen=True)
class Observation:
    status: str
    features: dict[str, int | float | None]
    ignored_refs: int | None = None
    limited_content: bool = False


def _missing(reason):
    return Observation(reason, dict.fromkeys(COLUMNS))


@lru_cache(maxsize=4096)
def _identity(host):
    try:
        ip = str(ipaddress.ip_address(host))
        return ip, ip, ""
    except ValueError:
        host = host.encode("idna").decode("ascii").lower()
        parts = _PSL(host)
        return host, parts.top_domain_under_registry_suffix or host, parts.domain or host


def _target(base, ref):
    try:
        parsed = urlsplit(urljoin(base, ref))
        if parsed.scheme in ("http", "https") and parsed.hostname:
            _ = parsed.port
            return _identity(parsed.hostname.rstrip("."))
    except ValueError:
        pass
    return None


def _tokens(text):
    text = unicodedata.normalize("NFC", text).casefold()
    return set(re.findall(r"[^\W_]+", text))


def _score(source, title):
    return len(source & title) / len(source) if source else 0.0


def extract_html_features_v3(url, html, *, status=200, content_type="text/html", history=None):
    """url là URL cuối. history gồm các cặp URL trước/sau, None nếu không biết."""
    if not 200 <= status < 300:
        return _missing("http_error")
    if content_type.partition(";")[0].strip().lower() not in ("text/html", "application/xhtml+xml"):
        return _missing("not_html")
    if html is None or not html.strip():
        return _missing("empty")
    page = _target("", url)
    if not page:
        return _missing("invalid_url")
    soup = BeautifulSoup(html, "html.parser")
    if soup.find(True) is None:
        return _missing("no_tags")
    _, site, domain = page
    base = url
    marker = soup.find("base", href=True)
    if marker and _target(url, marker["href"].strip()):
        base = urljoin(url, marker["href"].strip())

    internal = external = empty = ignored = social = 0
    for tag in soup.find_all(["a", "area"]):
        ref = tag.get("href", "").strip()
        if ref in ("", "#"):
            empty += 1
            continue
        target = _target(base, ref)
        if not target:
            ignored += 1
            continue
        if target[1] == site:
            internal += 1
        else:
            external += 1
        if target[1] in SOCIAL_HOSTS:
            social = 1

    external_form = 0
    for form in soup.find_all("form"):
        action = form.get("action", "").strip()
        target = _target(base, action) if action else page
        if target and target[1] != site:
            external_form = 1
            break

    redirects = self_redirects = None
    if history is not None:
        redirects = len(history)
        self_redirects = 0
        for old, new in history:
            before, after = _target("", old), _target("", new)
            if not before or not after:
                return _missing("invalid_history")
            self_redirects += int(before[1] == after[1])

    lines = html.replace("\r\n", "\n").replace("\r", "\n").removesuffix("\n").split("\n")
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    title_words = _tokens(title)
    if domain.startswith("xn--"):
        try:
            domain = domain.encode("ascii").decode("idna")
        except UnicodeError:
            pass
    domain_words = _tokens(domain)
    url_words = domain_words | _tokens(unquote(urlsplit(url).path))
    meta = {tag.get("name", "").strip().casefold() for tag in soup.find_all("meta")
            if tag.get("content", "").strip()}
    rels = [{value.casefold() for value in link.get("rel", [])}
            for link in soup.find_all("link") if link.get("href", "").strip()]
    inputs = {tag.get("type", "").strip().casefold() for tag in soup.find_all("input")}
    submit = any(tag.get("type", "submit").strip().casefold() in ("", "submit")
                 for tag in soup.find_all("button"))
    text = soup.get_text(" ", strip=True)
    scripts = soup.find_all("script")
    values = {
        "LineOfCode": len(lines), "LargestLineLength": max(map(len, lines)),
        "HasTitle": int(bool(title)),
        "DomainTitleMatchScore": _score(domain_words, title_words),
        "URLTitleMatchScore": _score(url_words, title_words),
        "HasFavicon": int(any(rel & {"icon", "apple-touch-icon", "mask-icon"} for rel in rels)),
        "Robots": int("robots" in meta), "IsResponsive": int("viewport" in meta),
        "NoOfURLRedirect": redirects, "NoOfSelfRedirect": self_redirects,
        "HasDescription": int("description" in meta),
        "NoOfPopup": sum(len(re.findall(r"\bwindow\s*\.\s*open\s*\(", tag.get_text()))
                         for tag in scripts),
        "NoOfiFrame": len(soup.find_all("iframe")), "HasExternalFormSubmit": external_form,
        "HasSocialNet": social, "HasSubmitButton": int(submit or bool(inputs & {"submit", "image"})),
        "HasHiddenFields": int("hidden" in inputs), "HasPasswordField": int("password" in inputs),
        "HasCopyrightInfo": int(bool(re.search(r"©|\bcopyright\b|\ball rights reserved\b", text, re.I))),
        "NoOfImage": len(soup.find_all("img")),
        "NoOfCSS": len(soup.find_all("style")) + sum("stylesheet" in rel for rel in rels),
        "NoOfJS": len(scripts), "NoOfSelfRef": internal,
        "NoOfEmptyRef": empty, "NoOfExternalRef": external,
    }
    for key, terms in KEYWORDS.items():
        values[key] = int(any(re.search(r"\b" + re.escape(t) + r"\b", text, re.I) for t in terms))
    # Chỉ đánh dấu chất lượng. Không coi vỏ ứng dụng là bằng chứng an toàn.
    body = soup.body or soup
    visible = " ".join(str(node).strip() for node in body.stripped_strings)
    interactive = body.find(["input", "form", "button", "textarea", "select", "img", "a"])
    limited = bool(scripts) and interactive is None and len(visible) < 120
    return Observation("ok", {key: values[key] for key in COLUMNS}, ignored, limited)


def from_response(response, history, final_url):
    """Adapter cho kết quả _safe_fetch của Backend, không tải lại trang."""
    return extract_html_features_v3(
        final_url, response.text, status=response.status_code,
        content_type=response.headers.get("Content-Type", ""), history=history)


def observe_url_v3(url, timeout=12, max_redirects=5):
    """Thu một lần bằng bộ tải hiện có, chỉ dùng khi gọi V3 tường minh."""
    from requests.exceptions import RequestException
    from .html_dom_feature_extractor import _safe_fetch

    try:
        result = _safe_fetch(url, timeout, max_redirects,
                             {"User-Agent": "PhishShield-AI-Graduation-Research/1.0"})
    except (RequestException, ValueError, OSError):
        return _missing("fetch_error")
    return from_response(*result)
