"""PhishShield AI - Bo trich xuat 19 dac trung URL/Domain theo PhiUSIIL.

Luu y ve nguon goc va do tuong thich
-----------------------------------
- Thu tu va ten cot duoc giu nguyen theo bo du lieu PhiUSIIL/model PhishShield.
- Cac truong DomainLength, TLDLength va NoOfSubDomain duoc doi chieu truc tiep
  voi CSV PhiUSIIL va co muc do tuong thich rat cao.
- Mot so truong URL trong CSV khong hoan toan dong nhat voi gia tri tinh truc
  tiep tu chuoi URL (dac biet URLLength va cac truong dem ky tu). Cac cong thuc
  ben duoi la ban tai tao thuc nghiem, khong phai ma nguon chinh thuc cua PhiUSIIL.
- CharContinuationRate duoc de None vi chua tim duoc cach tinh tai tao khop CSV.
  Pipeline model hien tai co SimpleImputer(strategy='median'), nen gia tri nay
  se duoc impute bang median da hoc khi du doan. Khong tu y gan 0.
- Khong bao gom 28 dac trung HTML/DOM hoac 19 dac trung RDAP/DNS.

Cach dung:
    from url_feature_extractor import extract_url_features
    features = extract_url_features("https://example.com/login")

Can cai dat rieng: khong. Chi su dung thu vien chuan Python.
"""

from __future__ import annotations

import ipaddress
import re
from typing import Optional, Union
from urllib.parse import urlsplit

Number = Union[int, float]
FeatureValue = Optional[Number]

URL_FEATURE_COLUMNS = [
    "URLLength",
    "DomainLength",
    "IsDomainIP",
    "CharContinuationRate",
    "TLDLength",
    "NoOfSubDomain",
    "HasObfuscation",
    "NoOfObfuscatedChar",
    "ObfuscationRatio",
    "NoOfLettersInURL",
    "LetterRatioInURL",
    "NoOfDegitsInURL",
    "DegitRatioInURL",
    "NoOfEqualsInURL",
    "NoOfQMarkInURL",
    "NoOfAmpersandInURL",
    "NoOfOtherSpecialCharsInURL",
    "SpacialCharRatioInURL",
    "IsHTTPS",
]

# Muc do tin cay mang tinh thuc nghiem, khong phai thong so do luong cua paper.
FEATURE_CONFIDENCE = {
    "URLLength": "approximate",
    "DomainLength": "high",
    "IsDomainIP": "high",
    "CharContinuationRate": "unavailable_imputed",
    "TLDLength": "high",
    "NoOfSubDomain": "high",
    "HasObfuscation": "approximate",
    "NoOfObfuscatedChar": "approximate",
    "ObfuscationRatio": "approximate",
    "NoOfLettersInURL": "approximate",
    "LetterRatioInURL": "approximate",
    "NoOfDegitsInURL": "high",
    "DegitRatioInURL": "approximate",
    "NoOfEqualsInURL": "high",
    "NoOfQMarkInURL": "high",
    "NoOfAmpersandInURL": "approximate",
    "NoOfOtherSpecialCharsInURL": "approximate",
    "SpacialCharRatioInURL": "approximate",
    "IsHTTPS": "high",
}

_SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*://")
_PERCENT_ENCODED = re.compile(r"%[0-9A-Fa-f]{2}")
_IPV4_TOKEN = re.compile(r"(?<![0-9])(?:[0-9]{1,3}\.){3}[0-9]{1,3}(?![0-9])")


def _prepare_url(url: str) -> tuple[str, str]:
    """Kiem tra URL va tao chuoi co scheme de urlsplit phan tich."""
    if not isinstance(url, str):
        raise TypeError("URL phai la chuoi.")
    raw = url.strip()
    if not raw:
        raise ValueError("URL khong duoc de trong.")
    parseable = raw if _SCHEME.match(raw) else f"http://{raw}"
    return raw, parseable


def _hostname(parseable_url: str) -> str:
    try:
        return (urlsplit(parseable_url).hostname or "").rstrip(".").lower()
    except ValueError as exc:
        raise ValueError(f"URL khong hop le: {exc}") from exc


def _contains_ip_address(hostname: str) -> int:
    """Nhan dien IP IPv4 dung ca khi IP nam o dau hostname phu."""
    for match in _IPV4_TOKEN.finditer(hostname):
        try:
            ipaddress.IPv4Address(match.group(0))
            return 1
        except ipaddress.AddressValueError:
            continue
    return 0


def _url_text_for_lexical_counts(raw_url: str) -> str:
    """Bo scheme va tien to www. theo xu huong dem ky tu quan sat trong CSV."""
    value = re.sub(r"^https?://", "", raw_url, flags=re.IGNORECASE)
    if value.lower().startswith("www."):
        value = value[4:]
    return value


def _safe_ratio(numerator: int, denominator: int) -> float:
    return round(numerator / denominator, 3) if denominator > 0 else 0.0


def extract_url_features(url: str) -> dict[str, FeatureValue]:
    """Trich xuat 19 dac trung URL/Domain theo ten va thu tu model.

    Chu y: mot so cong thuc la ban tai tao gan dung do khong co ma nguon tao
    PhiUSIIL. CharContinuationRate tra ve None de pipeline median-impute.
    """
    raw_url, parseable_url = _prepare_url(url)
    parsed = urlsplit(parseable_url)
    hostname = _hostname(parseable_url)

    # Dataset co URLLength thap hon len(URL) mot ky tu o phan lon mau.
    # Dung len(URL)-1 nhu mot quy uoc gan dung theo phan bo CSV; sai lech toi da
    # thuong chi 1 ky tu va khong co cach xac dinh chac chan tung truong hop moi.
    url_length = max(len(raw_url) - 1, 1)

    labels = [part for part in hostname.split(".") if part]
    tld = labels[-1] if labels else ""
    subdomain_count = max(hostname.count(".") - 1, 0) if hostname else 0

    lexical_url = _url_text_for_lexical_counts(raw_url)
    

    letters_count = sum(char.isalpha() for char in lexical_url)
    digits_count = sum(char.isdigit() for char in lexical_url)

    # So ky tu percent-encoded duoc tinh theo do dai token %XX (3 ky tu).
    # CSV co mot so dong khong the tai tao chinh xac do URL da duoc chuan hoa.
    encoded_tokens = _PERCENT_ENCODED.findall(raw_url)
    obfuscated_count = 3 * len(encoded_tokens)
    has_obfuscation = int(bool(encoded_tokens))

    # Cac ky tu =, ?, & duoc tach rieng; nhom Other gom cac ky tu khac
    # khong phai chu/so sau khi bo scheme va www.
    equals_count = raw_url.count("=")
    qmark_count = raw_url.count("?")
    ampersand_count = raw_url.count("&")
    other_special_count = sum(
        not char.isalnum() and char not in "=?&"
        for char in lexical_url
    )

    features: dict[str, FeatureValue] = {
        "URLLength": int(url_length),
        "DomainLength": int(len(hostname)),
        "IsDomainIP": _contains_ip_address(hostname),
        # Chua co cong thuc cong khai du de tai tao va chua tim duoc parity
        # voi CSV. None se duoc SimpleImputer cua pipeline xu ly.
        "CharContinuationRate": None,
        "TLDLength": int(len(tld)),
        "NoOfSubDomain": int(subdomain_count),
        "HasObfuscation": int(has_obfuscation),
        "NoOfObfuscatedChar": int(obfuscated_count),
        "ObfuscationRatio": _safe_ratio(obfuscated_count, url_length),
        "NoOfLettersInURL": int(letters_count),
        "LetterRatioInURL": _safe_ratio(letters_count, url_length),
        "NoOfDegitsInURL": int(digits_count),
        "DegitRatioInURL": _safe_ratio(digits_count, url_length),
        "NoOfEqualsInURL": int(equals_count),
        "NoOfQMarkInURL": int(qmark_count),
        "NoOfAmpersandInURL": int(ampersand_count),
        "NoOfOtherSpecialCharsInURL": int(other_special_count),
        "SpacialCharRatioInURL": _safe_ratio(other_special_count, url_length),
        "IsHTTPS": int(parsed.scheme.lower() == "https"),
    }

    return {name: features[name] for name in URL_FEATURE_COLUMNS}


def extract_url_feature_list(url: str) -> list[FeatureValue]:
    """Tra ve vector 19 gia tri theo dung thu tu URL_FEATURE_COLUMNS."""
    features = extract_url_features(url)
    return [features[name] for name in URL_FEATURE_COLUMNS]


if __name__ == "__main__":
    import json

    sample = "https://www.example.com/login?user=test&id=123"
    print(json.dumps(extract_url_features(sample), indent=2, ensure_ascii=False))
