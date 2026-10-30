import unittest
import numpy as np
import pandas as pd
from src.url_sgd_training import features,source_weights


class SourceBalancedURLTests(unittest.TestCase):
    def test_fixed_hash_features_require_no_fitted_global_statistics_and_ignore_protocol(self):
        transform=features()
        X=transform.transform(['http://example.test/Case?ID=A','https://example.test/Case?ID=A'])
        self.assertEqual(X.shape,(2,2**18+2**16))
        self.assertEqual((X[0]!=X[1]).nnz,0)
        self.assertTrue(np.isfinite(X.data).all())

    def test_training_weights_balance_classes_and_sources_without_using_validation(self):
        frame=pd.DataFrame({'source':['a','a','a','b','a','b'],'target':['benign','benign','benign','benign','phishing','phishing']})
        weight=source_weights(frame)
        self.assertTrue((weight>0).all())
        for label in ('benign','phishing'):
            mask=frame.target==label
            self.assertAlmostEqual(float(weight[mask].sum()),len(frame)/2,places=5)
            for source in ('a','b'):
                self.assertAlmostEqual(float(weight[mask&(frame.source==source)].sum()),len(frame)/4,places=5)


if __name__=='__main__': unittest.main()
