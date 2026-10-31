import unittest
from pathlib import Path
from unittest.mock import patch

from src import qr_extraction
from src.qr_extraction import classify_payload, clean_payload

FIXTURES = Path(__file__).parent / 'fixtures'
needs_decoder = unittest.skipUnless(qr_extraction.available(), 'zxing-cpp is not installed')


class PayloadTests(unittest.TestCase):
    def test_stray_control_characters_and_broken_bytes_are_removed_but_content_is_kept(self):
        self.assertEqual(clean_payload('\thttps://tab.example.org/path\n'), 'https://tab.example.org/path')
        self.assertEqual(clean_payload('https://x.example/home.html�'), 'https://x.example/home.html')

    def test_each_payload_kind_is_recognised(self):
        kinds = {'https://example.com/a': 'url', 'HTTP://EXAMPLE.COM': 'url', 'tel:+911234567890': 'phone_or_sms',
                 'smsto:12345:hi': 'phone_or_sms', 'mailto:a@b.example': 'email', 'WIFI:S:net;T:WPA;P:secret;;': 'wifi',
                 'otpauth://totp/x?secret=ABC': 'otp_secret', 'BEGIN:VCARD\nFN:A': 'contact', 'bitcoin:abc': 'text',
                 'ftp://host/file': 'other_uri', 'just words': 'text'}
        for payload, kind in kinds.items():
            with self.subTest(payload=payload):
                self.assertEqual(classify_payload(payload)['kind'], kind)

    def test_upi_payment_qr_exposes_payee_amount_and_note(self):
        info = classify_payload('upi://pay?pa=test.shop@ybl&pn=Test%20Shop&am=499&cu=INR&tn=refund%20now')
        self.assertEqual(info['kind'], 'upi_payment')
        self.assertEqual(info['parsed'], {'payee': 'test.shop@ybl', 'name': 'Test Shop', 'amount': '499', 'currency': 'INR',
                                          'note': 'refund now', 'merchant_code': None})

    def test_a_malformed_upi_payload_does_not_crash(self):
        self.assertEqual(classify_payload('upi://pay')['parsed']['payee'], None)

    def test_payloads_are_length_limited(self):
        self.assertLessEqual(len(classify_payload('https://x.example/' + 'a' * 10000)['payload']), qr_extraction.MAX_PAYLOAD)


class StatusTests(unittest.TestCase):
    def test_a_missing_decoder_is_reported_as_unavailable_not_as_no_codes(self):
        with patch.object(qr_extraction, 'available', return_value=False):
            for scan in (qr_extraction.scan_image, qr_extraction.scan_pdf):
                result = scan(FIXTURES / 'blank.png')
                self.assertEqual(result['status'], 'unavailable')
                self.assertEqual(result['codes'], [])

    @needs_decoder
    def test_a_corrupt_file_is_reported_as_failed_and_never_raises(self):
        for scan in (qr_extraction.scan_image, qr_extraction.scan_pdf):
            with self.subTest(scan=scan.__name__):
                result = scan(Path(__file__))  # a Python file is neither an image nor a PDF
                self.assertEqual(result['status'], 'failed')
                self.assertEqual(result['codes'], [])


@needs_decoder
class DecodeTests(unittest.TestCase):
    def test_a_url_code_is_decoded(self):
        result = qr_extraction.scan_image(FIXTURES / 'qr_url.png')
        self.assertEqual(result['status'], 'ok')
        self.assertEqual([(c['kind'], c['payload']) for c in result['codes']], [('url', 'https://example.com/satark-test')])
        self.assertEqual(result['codes'][0]['format'], 'QRCode')

    def test_a_upi_payment_code_is_decoded_and_parsed(self):
        code = qr_extraction.scan_image(FIXTURES / 'qr_upi.png')['codes'][0]
        self.assertEqual(code['kind'], 'upi_payment')
        self.assertEqual(code['parsed']['payee'], 'test.shop@ybl')

    def test_a_noisy_payload_is_cleaned(self):
        self.assertEqual(qr_extraction.scan_image(FIXTURES / 'qr_tab_noise.png')['codes'][0]['payload'],
                         'https://tab.example.org/path')

    def test_an_image_without_a_code_is_ok_with_no_codes(self):
        result = qr_extraction.scan_image(FIXTURES / 'blank.png')
        self.assertEqual((result['status'], result['codes']), ('ok', []))

    def test_a_code_inside_a_pdf_page_is_decoded_with_its_page_number(self):
        result = qr_extraction.scan_pdf(FIXTURES / 'pdf_with_qr.pdf')
        self.assertEqual(result['status'], 'ok')
        self.assertEqual([(c['payload'], c['page']) for c in result['codes']], [('https://example.com/satark-test', 1)])

    def test_repeated_payloads_are_reported_once(self):
        deduplicated = qr_extraction._finish([{'payload': 'a'}, {'payload': 'a'}, {'payload': 'b'}], [])
        self.assertEqual([c['payload'] for c in deduplicated['codes']], ['a', 'b'])

    def test_more_codes_than_the_limit_are_flagged_not_silently_dropped(self):
        many = qr_extraction._finish([{'payload': str(i)} for i in range(qr_extraction.MAX_CODES + 5)], [])
        self.assertEqual((len(many['codes']), many['truncated'], many['found']),
                         (qr_extraction.MAX_CODES, True, qr_extraction.MAX_CODES + 5))


if __name__ == '__main__': unittest.main()
