import unittest
import pandas as pd
import numpy as np
from src.communication_revision import weights,open_communication_run,communication_finalize,word_pipeline


class CommunicationRevisionTests(unittest.TestCase):
    def test_fixed_synthetic_weights_do_not_change_original_sample_weights(self):
        frame=pd.DataFrame({'origin':['unknown','synthetic','synthetic_contrast_v1']})
        np.testing.assert_array_equal(weights({'task':'email'},frame),[1.,1.,20.])
        np.testing.assert_array_equal(weights({'task':'transcript'},frame),[1.,1.,5.])

    def test_other_tasks_are_rejected_before_loading_files(self):
        with self.assertRaises(ValueError): open_communication_run('missing','url',{})

    def test_failed_development_gate_cannot_score_final_holdouts(self):
        with self.assertRaisesRegex(ValueError,'final scoring blocked'):
            communication_finalize({'validation':{'development_gates_passed':False}})

    def test_unicode_word_features_retain_negative_context(self):
        model=word_pipeline()
        texts=['never share your otp with callers','do not send your secret code',
               'tell me your otp immediately','send your secret code to me',
               'તમારો ઓટીપી કોઈને આપશો નહીં','તમારો ઓટીપી મને તરત જણાવો']
        model.fit(texts,['benign','benign','scam','scam','benign','scam'])
        features=model.named_steps['tfidf'].get_feature_names_out()
        self.assertIn('your otp',features)
        self.assertIn('તમારો',features)


if __name__=='__main__': unittest.main()
