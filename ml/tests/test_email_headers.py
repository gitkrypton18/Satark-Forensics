import unittest
from unittest.mock import patch
from src.email_headers import analyze_bytes, apply_dkim_verification, parse_authentication_results, organizational_domain, verify_dkim

BASE = (b"From: \"Bank Support\" <alerts@bank-secure.example>\nTo: u@example.org\nSubject: Verify\n"
        b"Date: Mon, 1 Jan 2024 10:00:00 +0000\nMessage-ID: <1@x>\n\nbody\n")


def mail(extra=b""):
    return extra + BASE


def codes(raw):
    return {f["code"] for f in analyze_bytes(raw)["flags"]}


class EmailHeaderTests(unittest.TestCase):
    def test_reply_to_and_return_path_on_other_domains_are_flagged_but_subdomains_are_not(self):
        self.assertIn("reply_to_differs", codes(mail(b"Reply-To: help@other.example\n")))
        self.assertIn("return_path_differs", codes(mail(b"Return-Path: <x@other.example>\n")))
        quiet = codes(mail(b"Reply-To: help@mail.bank-secure.example\nReturn-Path: <x@bounce.bank-secure.example>\n"))
        self.assertTrue(quiet.isdisjoint({"reply_to_differs", "return_path_differs"}))

    def test_display_name_that_shows_a_different_address_is_flagged(self):
        raw = b"From: \"support@paypal.com\" <x@evil.example>\n\nbody\n"
        self.assertIn("display_name_address_mismatch", codes(raw))

    def test_unquoted_comma_in_display_name_is_not_reported_as_two_senders(self):
        raw = b"From: Account team ,_<no-reply@a.example>\n\nbody\n"
        result = analyze_bytes(raw)
        self.assertEqual([a["address"] for a in result["from"]], ["no-reply@a.example"])
        self.assertNotIn("multiple_from", codes(raw))

    def test_empty_from_address_is_reported(self):
        self.assertIn("missing_from", codes(b"From: \"Facebook\" <>\n\nbody\n"))

    def test_authentication_results_are_parsed_and_failures_flagged_as_claims(self):
        raw = mail(b"Authentication-Results: mx.example; spf=fail smtp.mailfrom=a@evil.example; dkim=pass header.d=bank-secure.example; dmarc=fail header.from=bank-secure.example\n")
        parsed = analyze_bytes(raw)["authentication_results"][0]
        self.assertEqual(parsed["authserv"], "mx.example")
        self.assertEqual([(r["method"], r["result"]) for r in parsed["results"]], [("spf", "fail"), ("dkim", "pass"), ("dmarc", "fail")])
        found = codes(raw)
        self.assertIn("spf_fail_claimed", found); self.assertIn("dmarc_fail_claimed", found)
        self.assertNotIn("dkim_fail_claimed", found)
        self.assertEqual(analyze_bytes(raw)["verification"]["status"], "not_performed")

    def test_dkim_signature_for_another_domain_is_not_aligned(self):
        raw = mail(b"DKIM-Signature: v=1; a=rsa-sha256; d=mailer.example; s=k1; h=from:to; bh=x; b=y\n")
        result = analyze_bytes(raw)
        self.assertEqual(result["dkim_signatures"][0]["domain"], "mailer.example")
        self.assertIn("dkim_domain_not_aligned", codes(raw))
        self.assertNotIn("no_dkim_signature", codes(raw))

    def test_received_chain_is_read_and_capped(self):
        hops = b"".join(b"Received: from h%d.example (h%d.example [203.0.113.%d]) by mx.example; Mon, 1 Jan 2024 10:00:00 +0000\n" % (i, i, i % 250) for i in range(50))
        result = analyze_bytes(mail(hops))
        self.assertEqual(result["received_hops_total"], 50); self.assertEqual(len(result["received"]), 30)
        self.assertEqual(result["received"][0]["ips"], ["203.0.113.0"])

    def test_organizational_domain_uses_the_public_suffix_list(self):
        self.assertEqual(organizational_domain("mail.example.co.in"), "example.co.in")
        self.assertEqual(organizational_domain(""), "")

    def test_garbage_input_does_not_raise(self):
        analyze_bytes(b"\x00\xff not an email"); analyze_bytes(b"")

    def test_dkim_verification_reports_unavailable_rather_than_failing(self):
        self.assertEqual(verify_dkim(mail())["status"], "no_signature")
        signed = mail(b"DKIM-Signature: v=1; a=rsa-sha256; d=mailer.example; s=k1; h=from; bh=x; b=y\n")
        with patch("socket.socket.connect", side_effect=OSError("offline")):
            self.assertIn(verify_dkim(signed, timeout=0.5)["status"], ("unavailable", "fail"))

    def test_a_failed_dkim_verification_adds_a_finding_and_other_outcomes_do_not(self):
        raw = mail(b"DKIM-Signature: v=1; a=rsa-sha256; d=mailer.example; s=k1; h=from; bh=x; b=y\n")
        for status, expect_flag in (("fail", True), ("pass", False), ("unavailable", False), ("no_signature", False)):
            with self.subTest(status=status), patch("src.email_headers.verify_dkim", return_value={"status": status}):
                headers = apply_dkim_verification(analyze_bytes(raw), raw)
            self.assertEqual(headers["verification"]["status"], status)
            self.assertEqual("dkim_verification_failed" in {f["code"] for f in headers["flags"]}, expect_flag)

    def test_oversized_messages_are_not_sent_to_the_verifier(self):
        with patch("src.email_headers.verify_dkim", side_effect=AssertionError("must not run")):
            headers = apply_dkim_verification(analyze_bytes(b"From: a@b.example\n\nx"), b"x" * (5 * 1024 * 1024 + 1))
        self.assertEqual(headers["verification"]["status"], "skipped")

    def test_parse_authentication_results_ignores_unknown_clauses(self):
        self.assertEqual(parse_authentication_results(["mx.example; none"])[0]["results"], [])


if __name__ == "__main__":
    unittest.main()
