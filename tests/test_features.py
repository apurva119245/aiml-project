"""Feature extractor on hand-checked URLs, including edge cases."""
import numpy as np
import pytest

from src.features import FEATURE_NAMES, extract, extract_batch, parse_url, registered_domain


def feats(url):
    return dict(zip(FEATURE_NAMES, extract(url)))


def test_regular_url_hand_checked():
    f = feats("https://www.example.com/login?user=1&x=2")
    assert f["url_length"] == 40
    assert f["hostname_length"] == 15
    assert f["path_length"] == 6
    assert f["query_length"] == 10
    assert f["count_dots"] == 2
    assert f["count_slashes"] == 3
    assert f["count_equals"] == 2
    assert f["count_ampersand"] == 1
    assert f["count_digits"] == 2
    assert f["query_param_count"] == 2
    assert f["path_depth"] == 1
    assert f["subdomain_count"] == 1
    assert f["tld_length"] == 3
    assert f["domain_name_length"] == 7
    assert f["popular_tld"] == 1
    assert f["uses_https"] == 1
    assert f["has_scheme"] == 1
    assert f["suspicious_keyword_count"] == 1
    assert f["host_is_ip"] == 0
    assert f["has_port"] == 0


def test_ip_host_with_port():
    f = feats("http://192.168.0.1:8080/admin")
    assert f["host_is_ip"] == 1
    assert f["has_port"] == 1
    assert f["subdomain_count"] == 0
    assert f["tld_length"] == 0
    assert f["uses_https"] == 0
    assert f["hostname_length"] == len("192.168.0.1")


def test_punycode_host():
    f = feats("http://xn--pple-43d.com/")
    assert f["has_punycode"] == 1
    assert feats("http://apple.com/")["has_punycode"] == 0


def test_very_long_url():
    url = "http://a.com/" + "b" * 5000
    f = feats(url)
    assert f["url_length"] == 5013
    assert f["longest_token_length"] == 5000
    assert f["path_length"] == 5001


@pytest.mark.parametrize("url", ["", "   ", "http://", "http://[::1/abc", "::::", "%%%",
                                 "http://exa mple.com/ä?ß=1", "ftp://", None, "a" * 10000])
def test_malformed_urls_do_not_crash(url):
    v = extract(url)
    assert v.shape == (len(FEATURE_NAMES),)
    assert np.isfinite(v).all()


def test_scheme_less_url():
    p = parse_url("example.com/a/b")
    assert p.scheme == "" and p.host == "example.com" and p.path == "/a/b"
    assert feats("example.com/a/b")["has_scheme"] == 0


def test_shortener_hex_and_extension():
    assert feats("https://bit.ly/abc")["is_shortener"] == 1
    assert feats("http://a.com/%20%2F")["hex_encoded_count"] == 2
    assert feats("http://1.2.3.4/bin.sh")["suspicious_file_extension"] == 1
    assert feats("http://a.com/x//y")["double_slash_in_path"] == 1


def test_registered_domain_groups_subdomains():
    assert registered_domain("https://a.b.example.co.uk/x") == "example.co.uk"
    assert registered_domain("http://www.example.com") == "example.com"


def test_subset_extraction_matches_full_vector():
    url = "http://login-secure.example.com/verify?id=7"
    full = dict(zip(FEATURE_NAMES, extract(url)))
    names = ["url_entropy", "count_hyphens", "uses_https"]
    sub = extract(url, names)
    assert list(sub) == [full[n] for n in names]
    df = extract_batch([url], names)
    assert list(df.columns) == names
