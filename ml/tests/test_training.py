import unittest
import numpy as np
from src.features import text_pipeline
from src.training import InferencePipeline, threshold_on_validation, metrics


class TrainingUnitTests(unittest.TestCase):
    def test_calibration_bins_do_not_double_count_boundary_values(self):
        result=metrics(np.array(['a','b']),np.array(['a','b']),
                       np.array([[0.5,0.5],[0.5,0.5]]),['a','b'])
        self.assertAlmostEqual(result['expected_calibration_error_10_bins'],0.5)

    def test_calibration_uses_probability_of_threshold_selected_class(self):
        result=metrics(np.array(['benign']),np.array(['benign']),
                       np.array([[0.3,0.7]]),['benign','scam'])
        self.assertAlmostEqual(result['expected_calibration_error_10_bins'],0.7)

    def test_threshold_uses_declared_positive_column_not_assumed_order(self):
        classes=np.array(['scam','benign'])
        p=np.array([[0.8,0.2],[0.2,0.8],[0.6,0.4],[0.1,0.9]])
        threshold=threshold_on_validation(np.array(['scam','benign','scam','benign']),p,classes,'scam')
        self.assertTrue(0.2<threshold<=0.6)

    def test_single_class_validation_does_not_tune_threshold(self):
        self.assertEqual(threshold_on_validation(['scam'],np.array([[0.9,0.1]]),['scam','benign'],'scam'),0.5)

    def test_positive_only_test_does_not_claim_pr_auc_or_false_positive_rate(self):
        result=metrics(np.array(['phishing','phishing']),np.array(['phishing','benign']),
                       np.array([[0.2,0.8],[0.7,0.3]]),['benign','phishing'],'phishing')
        self.assertIsNone(result['pr_auc_average_precision'])
        self.assertIsNone(result['false_positive_rate'])
        self.assertFalse(result['probabilities_calibrated'])

    def test_multiclass_pr_auc_respects_class_column_order(self):
        result=metrics(np.array(['b','a','c']),np.array(['b','a','c']),
                       np.array([[0.8,0.1,0.1],[0.1,0.8,0.1],[0.1,0.1,0.8]]),['b','a','c'])
        self.assertEqual(result['one_vs_rest_pr_auc'],{'b':1.0,'a':1.0,'c':1.0})
        self.assertAlmostEqual(result['log_loss'],-np.log(0.8))

    def test_decision_wrapper_applies_exported_threshold(self):
        class Fake:
            classes_=np.array(['benign','scam'])
            def predict_proba(self,X):return np.array([[0.4,0.6] for _ in X])
        model=InferencePipeline(Fake(),0.7,'scam')
        self.assertEqual(model.predict(['x']).tolist(),['benign'])

    def test_unknown_positive_does_not_silently_index_wrong_class(self):
        class Fake:
            classes_=np.array(['benign','scam'])
            def predict_proba(self,X):return np.array([[0.4,0.6] for _ in X])
        with self.assertRaises(ValueError):
            InferencePipeline(Fake(),0.7,'wrong').predict(['x'])


if __name__=='__main__':unittest.main(verbosity=2)
