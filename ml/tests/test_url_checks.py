import os
import unittest
from unittest.mock import patch
from src import url_checks as uc


class FakeTransport(uc.Transport):
    """Scripted DNS and HTTP: nothing touches the network."""
    def __init__(self, dns, replies):
        self.dns, self.replies, self.contacted = dns, replies, []

    def resolve(self, host, port):
        return self.dns.get(host, [])

    def head(self, ip, scheme, host, port, path, timeout):
        self.contacted.append((ip, scheme, host, port, path))
        return self.replies[(host, path)]


def reply(status=200, location=None, tls=None):
    return {"status": status, "headers": {"location": location} if location else {}, "tls": tls}


GOOD_TLS = {"valid": True, "not_before": "Jan  1 00:00:00 2020 GMT", "not_after": "Jan  1 00:00:00 2099 GMT"}


class AddressTests(unittest.TestCase):
    def test_only_global_unicast_addresses_are_public(self):
        for bad in ("127.0.0.1", "10.0.0.5", "172.16.3.4", "192.168.1.1", "169.254.169.254", "100.64.0.1", "0.0.0.0",
                    "224.0.0.1", "240.0.0.1", "::1", "fe80::1", "fc00::1", "::ffff:127.0.0.1", "::ffff:10.0.0.1",
                    "2002:7f00:1::1", "not an ip"):
            with self.subTest(bad=bad):
                self.assertFalse(uc.is_public_ip(bad))
        for good in ("8.8.8.8", "93.184.216.34", "2606:4700:4700::1111"):
            with self.subTest(good=good):
                self.assertTrue(uc.is_public_ip(good))


class TargetTests(unittest.TestCase):
    def test_unsafe_targets_are_refused_before_any_lookup(self):
        for url in ("ftp://example.com/", "file:///etc/passwd", "javascript:alert(1)", "http://user:pw@example.com/",
                    "http://example.com:8080/", "https://example.com:22/", "http://127.0.0.1/", "http://[::1]/",
                    "http://2130706433/", "http://0x7f.0.0.1/", "http://017700000001/", "http://127.1/", "http://localhost/",
                    "http://printer.local/", "http://169.254.169.254/latest/meta-data/", "http:///nohost", "http://[bad"):
            with self.subTest(url=url), self.assertRaises(uc.Blocked):
                uc.validate_target(url)

    def test_normal_targets_are_accepted_and_idna_encoded(self):
        self.assertEqual(uc.validate_target("https://Example.COM./a?b=1")[:3], ("https", "example.com", 443))
        self.assertEqual(uc.validate_target("http://example.com:80/x")[1:], ("example.com", 80, "/x"))
        self.assertEqual(uc.validate_target("https://bücher.example/")[1], "xn--bcher-kva.example")
        self.assertEqual(uc.validate_target("https://example.com")[3], "/")


class CheckTests(unittest.TestCase):
    def test_a_name_that_resolves_to_a_private_address_is_blocked_and_never_contacted(self):
        t = FakeTransport({"evil.example": ["93.184.216.34", "10.0.0.7"]}, {})
        result = uc.check_url("https://evil.example/", t)
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(t.contacted, [])

    def test_each_redirect_hop_is_revalidated(self):
        t = FakeTransport({"a.example": ["93.184.216.34"], "b.example": ["127.0.0.1"]},
                          {("a.example", "/"): reply(302, "http://b.example/admin", GOOD_TLS)})
        result = uc.check_url("https://a.example/", t)
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(len(t.contacted), 1)
        self.assertEqual(len(result["hops"]), 1)

    def test_redirect_to_a_metadata_address_literal_is_blocked(self):
        t = FakeTransport({"a.example": ["93.184.216.34"]},
                          {("a.example", "/"): reply(301, "http://169.254.169.254/latest/", GOOD_TLS)})
        self.assertEqual(uc.check_url("https://a.example/", t)["status"], "blocked")

    def test_chain_is_followed_and_cross_domain_redirect_is_flagged(self):
        t = FakeTransport({"short.example": ["93.184.216.34"], "landing.test": ["8.8.8.8"]},
                          {("short.example", "/x"): reply(301, "https://landing.test/login?u=1", GOOD_TLS),
                           ("landing.test", "/login?u=1"): reply(200, None, GOOD_TLS)})
        result = uc.check_url("https://short.example/x", t)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["final_url"], "https://landing.test/login?u=1")
        self.assertIn("redirects_to_a_different_domain", result["flags"])
        self.assertEqual(len(result["hops"]), 2)
        self.assertEqual(t.contacted[1][0], "8.8.8.8")          # connected to the validated address

    def test_same_site_redirect_is_not_flagged_as_a_different_domain(self):
        t = FakeTransport({"example.com": ["93.184.216.34"], "www.example.com": ["93.184.216.34"]},
                          {("example.com", "/"): reply(301, "https://www.example.com/", GOOD_TLS),
                           ("www.example.com", "/"): reply(200, None, GOOD_TLS)})
        self.assertNotIn("redirects_to_a_different_domain", uc.check_url("https://example.com/", t)["flags"])

    def test_redirect_loops_stop(self):
        t = FakeTransport({"a.example": ["93.184.216.34"]}, {("a.example", "/"): reply(302, "https://a.example/", GOOD_TLS)})
        result = uc.check_url("https://a.example/", t)
        self.assertIn("too_many_redirects", result["flags"])
        self.assertEqual(len(t.contacted), uc.MAX_REDIRECTS + 1)

    def test_certificate_problems_are_flagged(self):
        t = FakeTransport({"a.example": ["93.184.216.34"]},
                          {("a.example", "/"): reply(200, None, {"valid": False, "error": "hostname mismatch"})})
        self.assertIn("certificate_invalid", uc.check_url("https://a.example/", t)["flags"])
        expired = {"valid": True, "not_before": "Jan  1 00:00:00 2019 GMT", "not_after": "Jan  1 00:00:00 2020 GMT"}
        t = FakeTransport({"a.example": ["93.184.216.34"]}, {("a.example", "/"): reply(200, None, expired)})
        self.assertIn("certificate_expired", uc.check_url("https://a.example/", t)["flags"])

    def test_plain_http_is_flagged(self):
        t = FakeTransport({"a.example": ["93.184.216.34"]}, {("a.example", "/"): reply(200)})
        self.assertIn("no_https", uc.check_url("http://a.example/", t)["flags"])

    def test_unresolvable_or_failing_hosts_are_unavailable_not_safe(self):
        self.assertEqual(uc.check_url("https://nx.example/", FakeTransport({}, {}))["status"], "unavailable")

        class Boom(FakeTransport):
            def head(self, *args):
                raise TimeoutError("slow")
        result = uc.check_url("https://a.example/", Boom({"a.example": ["93.184.216.34"]}, {}))
        self.assertEqual((result["status"], result["reason"]), ("unavailable", "TimeoutError"))

    def test_total_deadline_is_enforced(self):
        ticks = iter([0, 100, 200, 300])
        t = FakeTransport({"a.example": ["93.184.216.34"]}, {("a.example", "/"): reply(200)})
        result = uc.check_url("https://a.example/", t, clock=lambda: next(ticks))
        self.assertEqual(result["status"], "unavailable")
        self.assertEqual(t.contacted, [])

    def test_each_hop_gets_only_the_time_that_is_left(self):
        seen = []

        class Spy(FakeTransport):
            def head(self, ip, scheme, host, port, path, timeout):
                seen.append(timeout)
                return super().head(ip, scheme, host, port, path, timeout)

        ticks = iter([0, 1, 17])     # started, first loop check, budget calculation with 3 s of the 20 s left
        t = Spy({"a.example": ["93.184.216.34"]}, {("a.example", "/"): reply(200)})
        uc.check_url("https://a.example/", t, clock=lambda: next(ticks, 17))
        self.assertAlmostEqual(seen[0], 3.0)

    def test_a_name_lookup_that_never_returns_is_abandoned(self):
        import threading
        release = threading.Event()

        def hang(*args, **kwargs):
            release.wait(5)
            return []

        try:
            with patch("socket.getaddrinfo", side_effect=hang), patch.object(uc, "DNS_TIMEOUT", 0.2):
                result = uc.check_url("https://slow.example/")
        finally:
            release.set()
        self.assertEqual((result["status"], result["reason"]), ("unavailable", "TimeoutError"))


class EntryPointTests(unittest.TestCase):
    def test_nothing_runs_unless_requested_and_enabled(self):
        self.assertEqual(uc.check_urls(["https://a.example/"], requested=False)["status"], "not_requested")
        with patch.dict(os.environ, {"URL_CHECKS_ENABLED": ""}), patch("socket.getaddrinfo", side_effect=AssertionError("network")):
            self.assertEqual(uc.check_urls(["https://a.example/"], requested=True)["status"], "disabled_by_operator")

    def test_the_default_transport_never_connects_to_a_private_address(self):
        with patch.dict(os.environ, {"URL_CHECKS_ENABLED": "true"}), \
             patch("socket.getaddrinfo", return_value=[(2, 1, 6, "", ("10.1.2.3", 443))]), \
             patch("socket.create_connection", side_effect=AssertionError("connected")):
            out = uc.check_urls(["https://internal.example/"], requested=True)
        self.assertEqual(out["results"][0]["status"], "blocked")

    def test_url_count_is_limited_and_duplicates_collapse(self):
        t = FakeTransport({f"h{i}.example": ["93.184.216.34"] for i in range(9)},
                          {(f"h{i}.example", "/"): reply(200, None, GOOD_TLS) for i in range(9)})
        urls = [f"https://h{i}.example/" for i in range(9)] + ["https://h0.example/"]
        out = uc.check_urls(urls, requested=True, transport=t)
        self.assertEqual((out["checked"], out["skipped"]), (uc.MAX_URLS, 4))

    def test_response_parsing_reads_status_and_location_only(self):
        parsed = uc._parse_response(b"HTTP/1.1 302 Found\r\nLocation: /next\r\nSet-Cookie: a=b\r\n\r\nbody")
        self.assertEqual((parsed["status"], parsed["headers"]["location"]), (302, "/next"))
        self.assertIsNone(uc._parse_response(b"garbage")["status"])


class AnalyzeInputWiringTests(unittest.TestCase):
    def _run(self, request):
        import tempfile
        from src import analyze_local
        output = {"kind": "url", "warnings": [], "review_required": False}
        with tempfile.TemporaryDirectory() as root, patch.object(analyze_local, "analyze", return_value=output),              patch.object(analyze_local, "detect_languages", return_value={"predictions": []}),              patch("socket.getaddrinfo", return_value=[(2, 1, 6, "", ("10.0.0.1", 443))]):
            return analyze_local.analyze_input(request, root, executor=object())

    def test_no_network_activity_unless_the_job_opted_in(self):
        result = self._run({"kind": "url", "text": "https://a.example/"})
        self.assertEqual(result["network_checks"]["status"], "not_requested")

    def test_opt_in_with_the_operator_switch_off_is_reported_not_silently_ignored(self):
        result = self._run({"kind": "url", "text": "https://a.example/", "network_checks": True, "url_checks_enabled": False})
        self.assertEqual(result["network_checks"]["status"], "disabled_by_operator")
        self.assertTrue(any("not run" in w for w in result["warnings"]))

    def test_opt_in_with_the_switch_on_checks_the_url_and_blocks_private_resolution(self):
        result = self._run({"kind": "url", "text": "https://a.example/", "network_checks": True, "url_checks_enabled": True})
        self.assertEqual(result["network_checks"]["results"][0]["status"], "blocked")


    def test_dkim_is_verified_only_for_an_opted_in_email_file_when_the_operator_allows_it(self):
        import tempfile, os
        from src import analyze_local
        eml = b"From: a@bank.example\nSubject: s\n\nbody\n"
        for request_flags, expected in (({"network_checks": True, "url_checks_enabled": True}, "pass"),
                                        ({"network_checks": True, "url_checks_enabled": False}, "not_performed"),
                                        ({}, "not_performed")):
            with self.subTest(flags=request_flags), tempfile.TemporaryDirectory() as root:
                path = os.path.join(root, "m.eml")
                with open(path, "wb") as stream:
                    stream.write(eml)
                output = {"kind": "email", "warnings": [], "review_required": False}
                with patch.object(analyze_local, "analyze_file", return_value={**output, "media": {"text": "x", "headers": {"flags": [], "verification": {"status": "not_performed"}}}}), \
                     patch.object(analyze_local, "detect_languages", return_value={"predictions": []}), \
                     patch("src.email_headers.verify_dkim", return_value={"status": "pass"}):
                    result = analyze_local.analyze_input({"kind": "email_file", "path": path, **request_flags}, root, executor=object(), extractor=object())
                self.assertEqual(result["media"]["headers"]["verification"]["status"], expected)


if __name__ == "__main__":
    unittest.main()
