import unittest
import numpy as np
import pandas as pd
from src.url_hybrid import URLHybrid,capped_indices
from src.url_structural import URLStructuralFeatures


class HybridURLTests(unittest.TestCase):
    def test_cached_and_uncached_prediction_paths_match_and_ignore_protocol(self):
        texts=['http://ordinary.test/news','https://ordinary.test/news','http://normal.test/about','https://normal.test/about',
               'http://verify.test/login','https://verify.test/login','http://account.test/login','https://account.test/login']
        numeric=URLStructuralFeatures().transform(texts)
        model=URLHybrid().fit(texts,['benign']*4+['phishing']*4,numeric_features=numeric)
        np.testing.assert_allclose(model.predict_proba(texts),model.predict_proba(texts,numeric_features=numeric),atol=1e-10)
        p=model.predict_proba(['http://new.test/Case?ID=A','https://new.test/Case?ID=A'])
        np.testing.assert_array_equal(p[0],p[1])

    def test_domain_cap_is_deterministic_and_retains_both_labels(self):
        frame=pd.DataFrame({'record_id':[str(i).zfill(3) for i in range(20)],'group_id':['same']*20,
                            'target':['benign']*10+['phishing']*10})
        selected=capped_indices(frame)
        self.assertEqual(len(selected),10)
        self.assertEqual(set(frame.loc[selected].target),{'benign','phishing'})
        np.testing.assert_array_equal(selected,capped_indices(frame.sample(frac=1,random_state=7)))


if __name__=='__main__': unittest.main()
