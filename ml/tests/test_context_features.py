import unittest
from src.context_features import ContextSignals


class ContextFeatureTests(unittest.TestCase):
    def test_routine_delivery_without_payment_has_context_not_a_safe_verdict(self):
        row=ContextSignals().transform(['Your parcel is scheduled. No advance payment is requested.'])[0]
        self.assertEqual(row['no_payment_requested'],1)
        self.assertEqual(row['routine_status'],1)
        self.assertNotIn('safe',row)
        self.assertNotIn('label',row)

    def test_protective_warning_does_not_cancel_separate_coercive_signals(self):
        row=ContextSignals().transform(['Never share your OTP. Transfer money to my personal account immediately.'])[0]
        self.assertEqual(row['protective_secret_context'],1)
        self.assertEqual(row['private_payment_request'],1)
        self.assertEqual(row['urgent_threat'],1)
        self.assertEqual(row['mixed_protection_and_pressure'],1)

    def test_legitimate_promotion_and_secret_request_remain_distinct_observations(self):
        rows=ContextSignals().transform(['Advertisement: discounted courier subscription.','Tell me your OTP immediately.'])
        self.assertEqual(rows[0]['promotion'],1)
        self.assertEqual(rows[0]['secret_term'],0)
        self.assertEqual(rows[1]['promotion'],0)
        self.assertEqual(rows[1]['secret_term'],1)

    def test_hindi_and_gujarati_payment_negation_are_preserved(self):
        rows=ContextSignals().transform(['अग्रिम भुगतान नहीं मांगा जा रहा है।','આગોતરી ચુકવણી માંગવામાં આવતી નથી.'])
        self.assertTrue(all(row['no_payment_requested']==1 for row in rows))


if __name__=='__main__': unittest.main()
