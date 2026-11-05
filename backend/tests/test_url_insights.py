from app.services.risk_fusion import fuse
from app.services.url_insights import analyse


def codes(url):
    return {c for c, _, _ in analyse(url)["signals"]}


def status(url, label):
    return next(c["status"] for c in analyse(url)["checks"] if c["label"] == label)


def test_official_domain_is_named_not_called_safe():
    out = analyse("https://www.irctc.co.in/nget/train-search")
    assert out["owner"] == "Indian Railways (IRCTC)" and out["signals"] == []
    detail = next(c["detail"] for c in out["checks"] if c["label"] == "Whose domain")
    assert "not that this particular page is genuine" in detail and "safe" not in detail.lower()
    assert analyse("https://gemini.google.com/app")["owner"] == "Google (Gemini)"


def test_brand_imitation_and_typos_are_flagged_but_the_real_domain_is_not():
    assert "url_brand_lookalike" in codes("http://sbi-kyc-update.xyz/login")
    assert "url_brand_lookalike" in codes("https://hdfcbnk.com/netbanking")
    assert "url_brand_lookalike" in codes("https://irctc-refund.in/")
    assert "url_brand_lookalike" not in codes("https://www.onlinesbi.sbi/")
    assert "url_brand_lookalike" not in codes("https://example-shop.com/")


def test_shortener_free_hosting_http_and_risky_ending_are_weak_notes():
    assert codes("https://bit.ly/3abc") == {"url_shortener"}
    assert codes("https://ccts-demo.vercel.app/documents") == {"url_free_hosting"}
    assert "url_plain_http" in codes("http://example.org/a")
    assert "url_risky_tld" in codes("https://winprize.top/claim")
    assert status("https://ccts-demo.vercel.app/", "Hosting") == "note"


def test_look_alike_on_a_hosting_service_is_still_caught():
    assert {"url_brand_lookalike", "url_free_hosting"} <= codes("https://paytm-support.netlify.app/")


def _url_result(url, model_hit):
    label = "phishing" if model_hit else "benign"
    return {"kind": "url", "warnings": [], "observed_indicators": [{"type": "url", "normalized": url}],
            "components": {"urls": {"count": 1, "predictions": [{"label": label, "scores": {label: 0.9}}]}}}


def test_brand_imitation_plus_model_hit_is_high_and_alone_is_medium():
    assert fuse(_url_result("http://sbi-kyc-update.xyz/login", True))["risk_level"] == "high"
    assert fuse(_url_result("http://sbi-kyc-update.xyz/login", False))["risk_level"] == "medium"


def test_shortener_alone_is_low_not_medium():
    assert fuse(_url_result("https://bit.ly/3abc", False))["risk_level"] == "low"
