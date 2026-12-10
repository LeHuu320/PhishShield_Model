"""Trich xuat 28 dac trung HTML/DOM cho PhishShield AI.

Luu y: mot so cong thuc goc cua PhiUSIIL khong duoc cong bo day du.
Cac dac trung heuristic duoc ghi ro trong FEATURE_NOTES; can doi chieu dataset
truoc khi xem la tuong duong cong thuc goc.
"""
from __future__ import annotations

import ipaddress
import re
import socket
from collections import Counter
from typing import Any
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

HTML_FEATURE_COLUMNS = [
    "LineOfCode", "LargestLineLength", "HasTitle", "DomainTitleMatchScore",
    "URLTitleMatchScore", "HasFavicon", "Robots", "IsResponsive",
    "NoOfURLRedirect", "NoOfSelfRedirect", "HasDescription", "NoOfPopup",
    "NoOfiFrame", "HasExternalFormSubmit", "HasSocialNet", "HasSubmitButton",
    "HasHiddenFields", "HasPasswordField", "Bank", "Pay", "Crypto",
    "HasCopyrightInfo", "NoOfImage", "NoOfCSS", "NoOfJS", "NoOfSelfRef",
    "NoOfEmptyRef", "NoOfExternalRef",
]

FEATURE_NOTES = {
    "DomainTitleMatchScore": "Ty le token domain trung voi title (heuristic 0..1).",
    "URLTitleMatchScore": "Ty le token URL trung voi title (heuristic 0..1).",
    "Robots": "1 neu co meta robots hoac robots.txt truy cap duoc; khong khang dinh trung cong thuc goc.",
    "NoOfPopup": "Dem mau window.open trong HTML/JavaScript (heuristic).",
    "Bank/Pay/Crypto": "Tim tu khoa trong text, URL va thuoc tinh HTML (heuristic).",
    "NoOfURLRedirect": "So redirect HTTP quan sat duoc trong chuoi request.",
    "NoOfSelfRedirect": "So redirect ma hostname truoc/sau giong nhau.",
}

SOCIAL_HOSTS = {
    "facebook.com", "instagram.com", "twitter.com", "x.com", "linkedin.com",
    "youtube.com", "youtu.be", "tiktok.com", "pinterest.com", "reddit.com",
}
KEYWORDS = {
    "Bank": ("bank", "banking", "netbanking", "online banking"),
    "Pay": ("pay", "payment", "checkout", "billing"),
    "Crypto": ("crypto", "cryptocurrency", "bitcoin", "ethereum", "wallet"),
}


def _host(url: str) -> str:
    return (urlparse(url).hostname or "").lower().rstrip(".")


def _is_public_host(host: str) -> bool:
    """Chan localhost/IP noi bo de giam nguy co SSRF khi backend fetch URL."""
    if not host:
        return False
    try:
        addresses = [ipaddress.ip_address(host)]
    except ValueError:
        try:
            addresses = [ipaddress.ip_address(item[4][0]) for item in socket.getaddrinfo(host, None)]
        except (OSError, ValueError):
            return False
    return bool(addresses) and all(addr.is_global for addr in addresses)


def _safe_fetch(url: str, timeout: int, max_redirects: int, headers: dict[str, str]):
    current = url.strip()
    history: list[tuple[str, str]] = []
    session = requests.Session()
    for _ in range(max_redirects + 1):
        parsed = urlparse(current)
        if parsed.scheme not in {"http", "https"} or not _is_public_host(parsed.hostname or ""):
            raise ValueError("URL khong hop le hoac tro den dia chi noi bo/khong cong khai.")
        response = session.get(current, timeout=timeout, headers=headers, allow_redirects=False)
        if response.is_redirect or response.is_permanent_redirect:
            location = response.headers.get("Location")
            if not location:
                break
            next_url = urljoin(current, location)
            history.append((current, next_url))
            current = next_url
            continue
        return response, history, current
    raise requests.TooManyRedirects(f"Vuot qua gioi han {max_redirects} redirect.")


def _tokens(value: str) -> set[str]:
    return {part.lower() for part in re.findall(r"[a-zA-Z0-9]+", value) if len(part) > 1}


def _match_score(left: str, right: str) -> float:
    a, b = _tokens(left), _tokens(right)
    if not a or not b:
        return 0.0
    return round(len(a & b) / len(a), 4)


def _same_site(host_a: str, host_b: str) -> bool:
    return host_a == host_b or host_a.endswith("." + host_b) or host_b.endswith("." + host_a)


def extract_html_dom_features(url: str, timeout: int = 12, max_redirects: int = 5) -> dict[str, Any]:
    """Lay trang HTML va tra ve dict gom dung 28 dac trung HTML/DOM.

    Neu khong tai duoc trang, tra None cho 28 truong (khong tu dien 0).
    """
    result = {name: None for name in HTML_FEATURE_COLUMNS}
    headers = {"User-Agent": "Mozilla/5.0 (compatible; PhishShieldAI/1.0; +https://example.org/bot)"}
    try:
        response, history, final_url = _safe_fetch(url, timeout, max_redirects, headers)
        response.raise_for_status()
        content_type = response.headers.get("Content-Type", "").lower()
        if "html" not in content_type and not response.text.lstrip().lower().startswith(("<!doctype html", "<html")):
            return result
        html = response.text
        soup = BeautifulSoup(html, "html.parser")
        base_host = _host(url)
        final_host = _host(final_url)

        lines = html.splitlines() or [html]
        title = soup.title.get_text(" ", strip=True) if soup.title else ""
        parsed = urlparse(url)
        url_text = f"{parsed.hostname or ''} {parsed.path}"

        result.update({
            "LineOfCode": len(lines),
            "LargestLineLength": max((len(line) for line in lines), default=0),
            "HasTitle": int(bool(title)),
            "DomainTitleMatchScore": _match_score(base_host.replace(".", " "), title),
            "URLTitleMatchScore": _match_score(url_text.replace("/", " ").replace("-", " "), title),
            "HasFavicon": int(bool(soup.find("link", rel=lambda value: value and "icon" in str(value).lower()))),
            "IsResponsive": int(bool(soup.find("meta", attrs={"name": re.compile(r"^viewport$", re.I)}))),
            "NoOfURLRedirect": len(history),
            "NoOfSelfRedirect": sum(1 for old, new in history if _same_site(_host(old), _host(new))),
            "HasDescription": int(bool(soup.find("meta", attrs={"name": re.compile(r"^description$", re.I), "content": True}))),
            "NoOfPopup": len(re.findall(r"\bwindow\s*\.\s*open\s*\(", html, flags=re.I)),
            "NoOfiFrame": len(soup.find_all("iframe")),
            "HasSubmitButton": int(bool(soup.select('button[type="submit"], input[type="submit"], button:not([type])'))),
            "HasHiddenFields": int(bool(soup.select('input[type="hidden"]'))),
            "HasPasswordField": int(bool(soup.select('input[type="password"]'))),
            "HasCopyrightInfo": int(bool(re.search(r"©|\bcopyright\b|\ball rights reserved\b", soup.get_text(" ", strip=True), re.I))),
            "NoOfImage": len(soup.find_all("img")),
            "NoOfCSS": len(soup.find_all("link", rel=lambda value: value and "stylesheet" in str(value).lower())) + len(soup.find_all("style")),
            "NoOfJS": len(soup.find_all("script")),
        })

        # Robots: meta robots hoac robots.txt tai duoc tu cung origin.
        has_robots_meta = bool(soup.find("meta", attrs={"name": re.compile(r"^robots$", re.I)}))
        robots_ok = False
        try:
            robots_url = urljoin(f"{urlparse(final_url).scheme}://{urlparse(final_url).netloc}/", "robots.txt")
            if _is_public_host(_host(robots_url)):
                rr = requests.get(robots_url, timeout=min(timeout, 5), headers=headers, allow_redirects=False)
                robots_ok = rr.status_code == 200 and bool(rr.text.strip())
        except requests.RequestException:
            pass
        result["Robots"] = int(has_robots_meta or robots_ok)

        # Kiem tra action cua form co gui den mot host khac hay khong.
        external_form = False
        for form in soup.find_all("form"):
            action = form.get("action", "").strip()
            if action:
                target = urljoin(final_url, action)
                if _host(target) and not _same_site(_host(target), final_host):
                    external_form = True
                    break
        result["HasExternalFormSubmit"] = int(external_form)

        # Phan loai lien ket theo host cua trang sau redirect.
        self_refs = empty_refs = external_refs = 0
        for tag in soup.find_all(["a", "area"]):
            href = tag.get("href")
            if href is None or not href.strip() or href.strip() == "#":
                empty_refs += 1
                continue
            target = urljoin(final_url, href.strip())
            target_host = _host(target)
            if not target_host or _same_site(target_host, final_host):
                self_refs += 1
            elif urlparse(target).scheme in {"http", "https"}:
                external_refs += 1
        result["NoOfSelfRef"] = self_refs
        result["NoOfEmptyRef"] = empty_refs
        result["NoOfExternalRef"] = external_refs

        # Social links va tu khoa: xet noi dung trang, URL va cac thuoc tinh HTML.
        social_found = False
        for tag in soup.find_all(href=True):
            link_host = _host(urljoin(final_url, tag.get("href", "")))
            if any(link_host == domain or link_host.endswith("." + domain) for domain in SOCIAL_HOSTS):
                social_found = True
                break
        result["HasSocialNet"] = int(social_found)
        searchable = " ".join([url, html, soup.get_text(" ", strip=True)]).lower()
        for feature, words in KEYWORDS.items():
            result[feature] = int(any(word in searchable for word in words))

        return result
    except (requests.RequestException, ValueError, UnicodeError):
        return result


def extract_html_dom_feature_list(url: str, timeout: int = 12, max_redirects: int = 5) -> list[Any]:
    """Tra ve list 28 gia tri theo dung HTML_FEATURE_COLUMNS."""
    values = extract_html_dom_features(url, timeout=timeout, max_redirects=max_redirects)
    return [values[name] for name in HTML_FEATURE_COLUMNS]


if __name__ == "__main__":
    test_url = "https://example.com"
    features = extract_html_dom_features(test_url)
    print(f"URL kiem thu: {test_url}")
    for index, name in enumerate(HTML_FEATURE_COLUMNS, start=1):
        print(f"{index:02d}. {name}: {features[name]}")
    print(f"Tong so dac trung: {len(features)}")
