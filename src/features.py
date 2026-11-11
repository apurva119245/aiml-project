"""URL-only lexical and structural features.

One code path serves training and inference. Each URL is parsed once by
`parse_url` (urllib.parse + offline tldextract) and the parsed object is passed
to every feature function. Each feature is a small pure function so its cost
can be measured on its own.

Cost attribution: the tldextract lookup is used by several host features
(subdomain count, TLD length, domain name length, shortener flag, popular TLD),
so it is part of the shared parse, paid once by every subset, and is not
charged to any single feature.
"""
from __future__ import annotations

import ipaddress
import math
import re
from collections import Counter
from dataclasses import dataclass
from typing import Callable, Iterable, Sequence
from urllib.parse import urlsplit

import numpy as np
import pandas as pd
import tldextract

# Offline extractor: bundled public-suffix snapshot, no network, no disk cache.
_EXTRACTOR = tldextract.TLDExtract(suffix_list_urls=(), cache_dir=None)

SUSPICIOUS_KEYWORDS: tuple[str, ...] = (
    "login", "verify", "secure", "account", "update",
    "bank", "signin", "confirm", "password", "wallet",
)
SHORTENER_DOMAINS: frozenset[str] = frozenset({
    "bit.ly", "goo.gl", "tinyurl.com", "t.co", "ow.ly", "is.gd", "buff.ly",
    "adf.ly", "bit.do", "cutt.ly", "rebrand.ly", "shorturl.at", "tiny.cc",
    "rb.gy", "t.ly", "s.id", "v.gd", "lnkd.in", "db.tt", "qr.ae", "trib.al",
    "shorte.st", "bl.ink", "short.io", "soo.gd", "clck.ru", "u.to", "x.co",
})
POPULAR_TLDS: frozenset[str] = frozenset({"com", "org", "net", "edu", "gov"})
SUSPICIOUS_EXTENSIONS: tuple[str, ...] = (
    ".exe", ".dll", ".sh", ".bin", ".apk", ".zip", ".rar", ".scr", ".bat",
    ".jar", ".msi", ".vbs", ".ps1", ".cmd", ".arm", ".arm7", ".mips", ".x86",
    ".mpsl", ".m68k", ".ppc", ".spc", ".i686", ".sh4",
)
COUNTED_SPECIALS = frozenset("._-/@?=&%#~")

_TOKEN_RE = re.compile(r"[A-Za-z0-9]+")
_HEX_RE = re.compile(r"%[0-9A-Fa-f]{2}")


@dataclass(frozen=True, slots=True)
class ParsedURL:
    """A URL split into the parts the feature functions need."""

    raw: str
    scheme: str
    host: str
    has_port: bool
    path: str
    query: str
    subdomain: str
    domain: str
    suffix: str


def parse_url(url: str) -> ParsedURL:
    """Parse a raw URL string once. Never raises; never fetches anything."""
    raw = "" if url is None else str(url).strip()
    has_scheme = "://" in raw[:16]
    target = raw if has_scheme else "http://" + raw
    try:
        sp = urlsplit(target)
        netloc, path, query = sp.netloc, sp.path, sp.query
        scheme = sp.scheme.lower() if has_scheme else ""
    except ValueError:  # e.g. unbalanced IPv6 brackets
        rest = target.split("://", 1)[-1]
        netloc, _, tail = rest.partition("/")
        path, _, query = ("/" + tail).partition("?")
        scheme = raw.split("://", 1)[0].lower() if has_scheme else ""
    hostport = netloc.rsplit("@", 1)[-1]
    if hostport.startswith("["):
        host, _, after = hostport[1:].partition("]")
        has_port = after.startswith(":")
    else:
        host, sep, _ = hostport.partition(":")
        has_port = bool(sep)
    host = host.lower().rstrip(".")
    ext = _EXTRACTOR(host) if host else None
    return ParsedURL(
        raw=raw,
        scheme=scheme,
        host=host,
        has_port=has_port,
        path=path,
        query=query,
        subdomain=ext.subdomain if ext else "",
        domain=ext.domain if ext else "",
        suffix=ext.suffix if ext else "",
    )


def registered_domain(url: str) -> str:
    """Registered domain (domain + public suffix) used as the split group id."""
    p = parse_url(url)
    if p.domain and p.suffix:
        return f"{p.domain}.{p.suffix}"
    return p.host or p.raw.lower()


def _safe_ratio(num: float, den: float) -> float:
    return num / den if den else 0.0


def _entropy(text: str) -> float:
    if not text:
        return 0.0
    n = len(text)
    return -sum((c / n) * math.log2(c / n) for c in Counter(text).values())


# ---------------------------------------------------------------- length
def url_length(p: ParsedURL) -> float:
    return float(len(p.raw))


def hostname_length(p: ParsedURL) -> float:
    return float(len(p.host))


def path_length(p: ParsedURL) -> float:
    return float(len(p.path))


def query_length(p: ParsedURL) -> float:
    return float(len(p.query))


# ---------------------------------------------------------------- counts
def count_dots(p: ParsedURL) -> float:
    return float(p.raw.count("."))


def count_hyphens(p: ParsedURL) -> float:
    return float(p.raw.count("-"))


def count_underscores(p: ParsedURL) -> float:
    return float(p.raw.count("_"))


def count_slashes(p: ParsedURL) -> float:
    return float(p.raw.count("/"))


def count_digits(p: ParsedURL) -> float:
    return float(sum(ch.isdigit() for ch in p.raw))


def count_letters(p: ParsedURL) -> float:
    return float(sum(ch.isalpha() for ch in p.raw))


def count_at(p: ParsedURL) -> float:
    return float(p.raw.count("@"))


def count_question(p: ParsedURL) -> float:
    return float(p.raw.count("?"))


def count_equals(p: ParsedURL) -> float:
    return float(p.raw.count("="))


def count_ampersand(p: ParsedURL) -> float:
    return float(p.raw.count("&"))


def count_percent(p: ParsedURL) -> float:
    return float(p.raw.count("%"))


def count_hash(p: ParsedURL) -> float:
    return float(p.raw.count("#"))


def count_tilde(p: ParsedURL) -> float:
    return float(p.raw.count("~"))


def count_other_special(p: ParsedURL) -> float:
    return float(sum((not ch.isalnum()) and ch not in COUNTED_SPECIALS for ch in p.raw))


# ---------------------------------------------------------------- ratios
def digit_ratio(p: ParsedURL) -> float:
    return _safe_ratio(sum(ch.isdigit() for ch in p.raw), len(p.raw))


def letter_ratio(p: ParsedURL) -> float:
    return _safe_ratio(sum(ch.isalpha() for ch in p.raw), len(p.raw))


def uppercase_ratio(p: ParsedURL) -> float:
    return _safe_ratio(sum(ch.isupper() for ch in p.raw), len(p.raw))


def special_char_ratio(p: ParsedURL) -> float:
    return _safe_ratio(sum(not ch.isalnum() for ch in p.raw), len(p.raw))


# ---------------------------------------------------------------- host
def subdomain_count(p: ParsedURL) -> float:
    return float(len(p.subdomain.split("."))) if p.subdomain else 0.0


def host_is_ip(p: ParsedURL) -> float:
    try:
        ipaddress.ip_address(p.host)
        return 1.0
    except ValueError:
        return 0.0


def has_port(p: ParsedURL) -> float:
    return float(p.has_port)


def tld_length(p: ParsedURL) -> float:
    return float(len(p.suffix.rsplit(".", 1)[-1])) if p.suffix else 0.0


def has_punycode(p: ParsedURL) -> float:
    return float("xn--" in p.host)


def host_digit_ratio(p: ParsedURL) -> float:
    return _safe_ratio(sum(ch.isdigit() for ch in p.host), len(p.host))


def host_hyphen_count(p: ParsedURL) -> float:
    return float(p.host.count("-"))


def has_hyphen_in_domain(p: ParsedURL) -> float:
    return float("-" in p.host)


def domain_name_length(p: ParsedURL) -> float:
    return float(len(p.domain))


def popular_tld(p: ParsedURL) -> float:
    return float(p.suffix.rsplit(".", 1)[-1] in POPULAR_TLDS) if p.suffix else 0.0


def has_scheme(p: ParsedURL) -> float:
    return float(bool(p.scheme))


# ---------------------------------------------------------------- path / query
def path_depth(p: ParsedURL) -> float:
    return float(sum(1 for seg in p.path.split("/") if seg))


def query_param_count(p: ParsedURL) -> float:
    return float(sum(1 for part in p.query.split("&") if part)) if p.query else 0.0


def double_slash_in_path(p: ParsedURL) -> float:
    return float("//" in p.path)


def hex_encoded_count(p: ParsedURL) -> float:
    return float(len(_HEX_RE.findall(p.raw)))


def suspicious_file_extension(p: ParsedURL) -> float:
    return float(p.path.lower().endswith(SUSPICIOUS_EXTENSIONS))


# ---------------------------------------------------------------- entropy
def url_entropy(p: ParsedURL) -> float:
    return _entropy(p.raw)


def host_entropy(p: ParsedURL) -> float:
    return _entropy(p.host)


# ---------------------------------------------------------------- tokens
def longest_token_length(p: ParsedURL) -> float:
    return float(max((len(t) for t in _TOKEN_RE.findall(p.raw)), default=0))


def token_count(p: ParsedURL) -> float:
    return float(len(_TOKEN_RE.findall(p.raw)))


# ---------------------------------------------------------------- semantics
def suspicious_keyword_count(p: ParsedURL) -> float:
    low = p.raw.lower()
    return float(sum(low.count(k) for k in SUSPICIOUS_KEYWORDS))


def is_shortener(p: ParsedURL) -> float:
    return float(f"{p.domain}.{p.suffix}" in SHORTENER_DOMAINS)


def uses_https(p: ParsedURL) -> float:
    return float(p.scheme == "https")


FeatureFn = Callable[[ParsedURL], float]

FEATURES: dict[str, FeatureFn] = {
    f.__name__: f
    for f in (
        url_length, hostname_length, path_length, query_length,
        count_dots, count_hyphens, count_underscores, count_slashes,
        count_digits, count_letters, count_at, count_question, count_equals,
        count_ampersand, count_percent, count_hash, count_tilde,
        count_other_special,
        digit_ratio, letter_ratio, uppercase_ratio, special_char_ratio,
        subdomain_count, host_is_ip, has_port, tld_length, has_punycode,
        host_digit_ratio, host_hyphen_count, has_hyphen_in_domain,
        domain_name_length, popular_tld, has_scheme,
        path_depth, query_param_count, double_slash_in_path, hex_encoded_count,
        suspicious_file_extension,
        url_entropy, host_entropy,
        longest_token_length, token_count,
        suspicious_keyword_count, is_shortener, uses_https,
    )
}

#: Fixed feature order shared by training, benchmarking and the app.
FEATURE_NAMES: list[str] = list(FEATURES)

#: Plain-language descriptions used by the app's cue display.
FEATURE_DESCRIPTIONS: dict[str, str] = {
    "url_length": "URL length (characters)",
    "hostname_length": "host name length",
    "path_length": "path length",
    "query_length": "query string length",
    "count_dots": "number of dots",
    "count_hyphens": "number of hyphens",
    "count_underscores": "number of underscores",
    "count_slashes": "number of slashes",
    "count_digits": "number of digits",
    "count_letters": "number of letters",
    "count_at": "number of '@' signs",
    "count_question": "number of '?' signs",
    "count_equals": "number of '=' signs",
    "count_ampersand": "number of '&' signs",
    "count_percent": "number of '%' signs",
    "count_hash": "number of '#' signs",
    "count_tilde": "number of '~' signs",
    "count_other_special": "other special characters",
    "digit_ratio": "share of digits",
    "letter_ratio": "share of letters",
    "uppercase_ratio": "share of uppercase letters",
    "special_char_ratio": "share of special characters",
    "subdomain_count": "number of subdomains",
    "host_is_ip": "host is a raw IP address",
    "has_port": "explicit port in host",
    "tld_length": "top-level domain length",
    "has_punycode": "punycode (xn--) in host",
    "host_digit_ratio": "share of digits in host",
    "host_hyphen_count": "hyphens in host",
    "has_hyphen_in_domain": "host contains a hyphen",
    "domain_name_length": "registered domain name length",
    "popular_tld": "common TLD (.com/.org/.net/.edu/.gov)",
    "has_scheme": "URL has an explicit scheme",
    "path_depth": "path depth (segments)",
    "query_param_count": "number of query parameters",
    "double_slash_in_path": "'//' inside the path",
    "hex_encoded_count": "percent-encoded characters",
    "suspicious_file_extension": "path ends in an executable/archive extension",
    "url_entropy": "character entropy of the URL",
    "host_entropy": "character entropy of the host",
    "longest_token_length": "longest word/token length",
    "token_count": "number of tokens",
    "suspicious_keyword_count": "suspicious keywords (login, verify, ...)",
    "is_shortener": "known URL-shortener domain",
    "uses_https": "uses HTTPS",
}
assert set(FEATURE_DESCRIPTIONS) == set(FEATURE_NAMES)


def extract(url: str, names: Sequence[str] | None = None) -> np.ndarray:
    """Return the feature vector for one URL, in `names` order (default all)."""
    p = parse_url(url)
    fns = FEATURES if names is None else {n: FEATURES[n] for n in names}
    return np.fromiter((fn(p) for fn in fns.values()), dtype=np.float64, count=len(fns))


def extract_parsed(p: ParsedURL, fns: Sequence[FeatureFn]) -> list[float]:
    """Apply pre-resolved feature functions to a parsed URL (hot path)."""
    return [fn(p) for fn in fns]


def extract_batch(urls: Iterable[str], names: Sequence[str] | None = None) -> pd.DataFrame:
    """Feature matrix for many URLs as a DataFrame with `names` columns."""
    cols = list(FEATURE_NAMES if names is None else names)
    fns = [FEATURES[n] for n in cols]
    rows = [extract_parsed(parse_url(u), fns) for u in urls]
    return pd.DataFrame(rows, columns=cols, dtype=np.float64)
