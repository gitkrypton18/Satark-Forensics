import tempfile
import unittest
from pathlib import Path

from src import private_sms as ps

XML = """<?xml version='1.0' encoding='UTF-8'?>
<smses count="6">
<sms address="HDFCBK" date="1700000000000" type="1" body="Your OTP is 482913. Do not share it with anyone." contact_name="(Unknown)" />
<sms address="HDFCBK" date="1700000000500" type="1" body="Your OTP is 482913. Do not share it with anyone." contact_name="(Unknown)" />
<sms address="+919876543210" date="1700000001000" type="1" body="see you at dinner" contact_name="Friend" />
<sms address="+919876543210" date="1700000002000" type="2" body="ok" contact_name="Friend" />
<sms address="+919812345678" date="1700000003000" type="1" body="Claim your prize now http://win-big.example/a?token=SECRET123" contact_name="(Unknown)" />
<mms date="1700000004000"><parts><part data="AAAA"/></parts></mms>
</smses>
"""


class MaskTests(unittest.TestCase):
    def test_otp_and_phone_and_account_are_masked(self):
        out = ps.mask_text("Your OTP is 482913 for A/c XX1234. Call 9876543210 or +91 98123 45678.")
        self.assertNotIn("482913", out)
        self.assertNotIn("9876543210", out)
        self.assertNotIn("98123", out)
        self.assertIn("[OTP]", out)
        self.assertIn("[PHONE]", out)

    def test_url_keeps_host_only_and_drops_tokens(self):
        out = ps.mask_text("Login at https://user:pw@secure.example.com/path?token=abc123&x=1 now")
        self.assertIn("[URL:secure.example.com]", out)
        self.assertNotIn("abc123", out)
        self.assertNotIn("pw", out)

    def test_upi_email_names_long_numbers(self):
        out = ps.mask_text("Dear Ramesh, paid to rahul@okaxis ref 123456789012 mail a.b@gmail.com")
        for secret in ("Ramesh", "rahul@okaxis", "123456789012", "a.b@gmail.com"):
            self.assertNotIn(secret, out)

    def test_plain_numbers_without_otp_context_survive(self):
        self.assertIn("2024", ps.mask_text("Offer valid till 2024"))

    def test_sender_masking(self):
        self.assertEqual(ps.mask_sender("hdfcbk"), "HDFCBK")
        self.assertEqual(ps.mask_sender("+919876543210"), "[PHONE…10]")


class IterTests(unittest.TestCase):
    def test_filtering_dedup_and_mms_skipped(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "sms.xml"
            path.write_text(XML, encoding="utf-8")
            stats: dict = {}
            kept = list(ps.iter_messages([path, path], stats=stats))
        senders = sorted(m.sender for m in kept)
        self.assertEqual(senders, ["+919812345678", "HDFCBK"])  # HDFC rows half a second apart count as one
        self.assertEqual(stats["mms_skipped"], 2)          # one per pass over the file
        self.assertEqual(stats["outgoing_dropped"], 2)
        self.assertEqual(stats["personal_dropped"], 2)
        self.assertEqual(stats["duplicates_dropped"], 4)
        self.assertEqual(stats["kept"], 2)


if __name__ == "__main__":
    unittest.main()
