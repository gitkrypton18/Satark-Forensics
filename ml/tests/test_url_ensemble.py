import unittest
import numpy as np
from src.url_ensemble import URLBlend


class ConstantComponent:
    def __init__(self,probability,classes=('benign','phishing')):
        self.probability=probability; self.classes_=np.array(classes)
    def predict_proba(self,X): return np.tile([1-self.probability,self.probability],(len(X),1))


class URLBlendTests(unittest.TestCase):
    def test_class_order_mismatch_is_rejected_before_averaging(self):
        model=URLBlend(ConstantComponent(.2),ConstantComponent(.8,('phishing','benign')),.5)
        with self.assertRaises(ValueError): model.predict_proba(['https://example.test/'])

    def test_weights_form_the_expected_normalized_convex_combination(self):
        model=URLBlend(ConstantComponent(.2),ConstantComponent(.8),.25)
        p=model.predict_proba(['https://example.test/','http://example.test/'])
        np.testing.assert_allclose(p,np.tile([.35,.65],(2,1)))
        np.testing.assert_allclose(p.sum(1),1)
        self.assertEqual(model.predict(['https://example.test/']).tolist(),['phishing'])

    def test_extrapolating_weights_are_rejected(self):
        model=URLBlend(ConstantComponent(.2),ConstantComponent(.8),1.5)
        with self.assertRaises(ValueError): model.predict_proba(['https://example.test/'])


if __name__=='__main__': unittest.main()
