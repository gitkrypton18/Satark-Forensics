import unittest
import numpy as np
from src.url_robust_training import candidate


class RobustRecipeTests(unittest.TestCase):
    def test_fitted_pipeline_is_protocol_invariant_and_preserves_path_signal(self):
        model=candidate()
        model.fit(['http://ordinary.test/news','https://ordinary.test/news','http://normal.test/about','https://normal.test/about',
                   'http://verify.test/login','https://verify.test/login','http://account.test/login','https://account.test/login'],
                  ['benign']*4+['phishing']*4)
        values=['http://new.test/Case?ID=A','https://new.test/Case?ID=A','new.test/Case?ID=A']
        scores=model.predict_proba(values)
        np.testing.assert_allclose(scores[0],scores[1],rtol=0,atol=0)
        np.testing.assert_allclose(scores[0],scores[2],rtol=0,atol=0)
        transformed=model.named_steps['scheme_neutral'].transform(values)
        self.assertEqual(transformed,['new.test/Case?ID=A']*3)
        self.assertTrue(np.isfinite(scores).all())

    def test_invalid_scheme_never_reaches_the_vectorizer(self):
        with self.assertRaises(ValueError): candidate().fit(['file:///tmp/item','https://example.test/a'],['benign','phishing'])


if __name__=='__main__':unittest.main()
