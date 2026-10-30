import unittest
from src.protocol_stress import protocol_variant


class ProtocolStressTests(unittest.TestCase):
    def test_variant_changes_scheme_preserving_case_sensitive_path_query_and_host(self):
        self.assertEqual(protocol_variant('https://EXAMPLE.COM/Account?Code=X'),
                         'http://example.com/Account?Code=X')
        self.assertEqual(protocol_variant(protocol_variant('https://example.com/a?B=C')),
                         'https://example.com/a?B=C')

    def test_invalid_scheme_is_not_converted_to_a_valid_example(self):
        with self.assertRaises(ValueError):
            protocol_variant('javascript://example.com')


if __name__=='__main__':unittest.main(verbosity=2)
