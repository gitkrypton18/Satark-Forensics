import unittest
import numpy as np
from sklearn.base import clone
from src.features import URLFeatures, entropy, url_pipeline, text_pipeline


class FeatureUnitTests(unittest.TestCase):
    def test_url_character_candidate_validates_inputs_and_handles_new_domains(self):
        model=url_pipeline('char_tfidf')
        model.fit(['https://a.example/about','https://b.example/about',
                   'http://192.0.2.1/login','http://192.0.2.2/login'],
                  ['benign','benign','phishing','phishing'])
        p=model.predict_proba(['https://unseen.invalid/about'])
        self.assertTrue(np.isfinite(p).all())
        np.testing.assert_allclose(p.sum(axis=1),[1])
        with self.assertRaises(ValueError):
            model.predict(['javascript://example.com'])
    def test_url_features_are_finite_and_have_no_training_targets(self):
        rows = URLFeatures().transform(['https://example.com/Account?x=1',
            'http://192.0.2.1:8080/login','https://xn--bcher-kva.example/a%20b'])
        self.assertEqual(rows[1]['is_ip'],1)
        self.assertEqual(rows[0]['is_https'],1)
        self.assertTrue(all(np.isfinite(v) for r in rows for v in r.values() if not isinstance(v,str)))
        self.assertNotIn('label',rows[0])
        self.assertNotIn('source',rows[0])

    def test_invalid_url_fails_explicitly(self):
        with self.assertRaises(ValueError):
            URLFeatures().transform(['javascript://example.com'])
        with self.assertRaises(ValueError):
            URLFeatures().transform([None])

    def test_entropy_contract(self):
        self.assertEqual(entropy(''),0)
        self.assertEqual(entropy('aaaa'),0)
        self.assertAlmostEqual(entropy('ab'),1)

    def test_url_pipeline_handles_unseen_tld_and_is_cloneable(self):
        model = clone(url_pipeline())
        model.fit(['https://a.example/','https://b.example/about',
                   'http://192.0.2.1/login','http://192.0.2.2/verify'], ['benign','benign','phishing','phishing'])
        p = model.predict_proba(['https://new.invalid/'])
        self.assertEqual(p.shape,(1,2))
        np.testing.assert_allclose(p.sum(axis=1),[1])

    def test_vectorizer_is_fitted_only_to_training_text(self):
        model = text_pipeline('word')
        model.fit(['ordinary greeting ordinary greeting','ordinary friendly greeting',
                   'suspicious request suspicious request','suspicious urgent request'],
                  ['benign','benign','scam','scam'])
        self.assertNotIn('heldoutonlyword',model.named_steps['tfidf'].vocabulary_)
        p = model.predict_proba(['heldoutonlyword नमस्ते ગુજરાતી'])
        self.assertEqual(p.shape,(1,2))
        self.assertTrue(np.isfinite(p).all())


if __name__=='__main__':
    unittest.main(verbosity=2)
