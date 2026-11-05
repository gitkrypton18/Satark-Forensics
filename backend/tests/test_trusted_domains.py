import pytest

from app.services.risk_fusion import fuse
from app.services.trusted_domains import is_trusted


@pytest.mark.parametrize("url", [
    "https://play.google.com/store/apps/details?id=x", "https://apps.apple.com/in/app/x", "https://amazon.in/dp/1",
    "https://tiny.jio.com/abc", "http://t.jio/xyz", "https://enquiry.indianrail.gov.in/", "https://1.hdfc.bank.in/a",
    "https://www.youtube.com/watch?v=1", "phon.pe", "https://youtu.be/abc123",
])
def test_official_hosts_are_trusted(url):
    assert is_trusted(url)


@pytest.mark.parametrize("url", [
    "https://google.com.evil.example/login", "https://notamazon.in/", "https://sites.google.com/view/kyc",
    "https://docs.google.com/forms/d/e/x", "https://storage.googleapis.com/b/x", "https://bit.ly/3abc",
    "http://192.168.0.1/", "http://10.0.0.5:8080/x", "https://hdfcbk.io/a", "https://gov.in.evil.example/", "",
    "https://evil.example/https://play.google.com/", "https://play.google.com@evil.example/",
    "https://youtu.be.evil.example/abc123",
])
def test_lookalikes_hosting_and_shorteners_are_not(url):
    assert not is_trusted(url)


def _message(urls, flagged_index=0):
    labels = ["phishing" if i == flagged_index else "benign" for i in range(len(urls))]
    return {
        "kind": "message", "warnings": [],
        "components": {"message": {"predictions": [{"label": "benign", "scores": {"benign": 0.9}}]},
                       "urls": {"count": len(urls), "predictions": [{"label": l, "scores": {l: 0.9}} for l in labels]}},
        "observed_indicators": [{"type": "url", "normalized": u} for u in urls],
    }


def test_url_model_hit_on_an_official_link_is_dropped_and_explained():
    out = fuse(_message(["https://play.google.com/store"]))
    assert out["risk_level"] == "insufficient_evidence"
    assert any("well-known official domains" in text for text in out["limitations"])


def test_url_model_hit_on_an_unknown_link_still_counts():
    assert fuse(_message(["https://hdfcbk.io/a"]))["risk_level"] == "medium"


def test_alignment_keeps_the_hit_that_belongs_to_the_untrusted_link():
    both = _message(["https://amazon.in/x", "https://evil.example/login"], flagged_index=1)
    assert fuse(both)["risk_level"] == "medium"
    only_trusted_flagged = _message(["https://amazon.in/x", "https://evil.example/login"], flagged_index=0)
    assert fuse(only_trusted_flagged)["risk_level"] == "insufficient_evidence"
