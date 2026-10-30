import unittest
from src.url_robust_data import scheme_free


class SchemeNeutralURLTests(unittest.TestCase):
    def test_protocol_changes_cannot_change_learned_text(self):
        self.assertEqual(scheme_free('https://Example.test/Account?ID=One'),scheme_free('http://example.test/Account?ID=One'))

    def test_missing_scheme_does_not_create_a_source_marker(self):
        self.assertEqual(scheme_free('example.test/Account?ID=One'),scheme_free('https://example.test/Account?ID=One'))

    def test_case_sensitive_path_query_and_userinfo_are_preserved(self):
        self.assertEqual(scheme_free('https://bank.test@OTHER.test/Case?ID=A#fragment'),'bank.test@other.test/Case?ID=A')
        self.assertNotEqual(scheme_free('https://example.test/Case'),scheme_free('https://example.test/case'))

    def test_invalid_url_is_rejected(self):
        with self.assertRaises(ValueError): scheme_free('file:///tmp/item')


if __name__=='__main__': unittest.main()
