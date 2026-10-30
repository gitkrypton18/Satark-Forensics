import unittest
import numpy as np
from src.url_structural import URLStructuralFeatures,neutral


class StructuralURLTests(unittest.TestCase):
    def test_protocol_and_default_ports_do_not_change_features(self):
        values=['http://example.test/Case?ID=A','https://example.test/Case?ID=A',
                'http://example.test:443/Case?ID=A','https://example.test:80/Case?ID=A']
        matrix=URLStructuralFeatures().transform(values)
        for row in matrix: np.testing.assert_array_equal(row,matrix[0])
        self.assertTrue(np.isfinite(matrix).all())

    def test_userinfo_and_nonstandard_ports_are_preserved(self):
        self.assertEqual(neutral('https://bank.test@OTHER.test:8080/Case?ID=A'),'http://bank.test@other.test:8080/Case?ID=A')
        features=URLStructuralFeatures(); row=features.transform(['http://bank.test@other.test:8080/a'])[0]
        names=features.get_feature_names_out().tolist()
        self.assertEqual(row[names.index('has_userinfo')],1)
        self.assertEqual(row[names.index('has_port')],1)
        self.assertNotIn('is_https',names)

    def test_fitting_does_not_change_a_fixed_unlearned_representation(self):
        features=URLStructuralFeatures(); before=features.transform(['https://new.test/login'])
        features.fit(['https://other.test/about'],['benign'])
        np.testing.assert_array_equal(before,features.transform(['http://new.test/login']))


if __name__=='__main__': unittest.main()
