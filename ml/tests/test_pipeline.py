import unittest
import tempfile
import json
from pathlib import Path
from src.pipeline import analyze,validate_request,PortableExecutor,labels_from_scores,CachedExecutor
from types import SimpleNamespace
import numpy as np
from contextvars import ContextVar


class PipelineTests(unittest.TestCase):
    def test_one_pass_decisions_keep_binary_threshold_and_class_order(self):
        model=SimpleNamespace(classes_=np.array(['scam','safe']),positive_label='scam',threshold=.6)
        result=labels_from_scores(model,np.array([[.6,.4],[.59,.41]]))
        self.assertEqual(result.tolist(),['scam','safe'])
        model=SimpleNamespace(classes_=np.array(['benign','scam','spam']),positive_label='scam',threshold=.9)
        self.assertEqual(labels_from_scores(model,np.array([[.1,.5,.4]])).tolist(),['scam'])

    def test_request_feature_cache_is_cleared_and_nested_calls_are_isolated(self):
        executor=CachedExecutor.__new__(CachedExecutor)
        executor._request_features=ContextVar('fixture_cache',default=None)
        with executor.request_scope():
            executor._request_features.get()['example']='fixture matrix'
            with executor.request_scope(): self.assertEqual(executor._request_features.get(),{})
            self.assertEqual(executor._request_features.get()['example'],'fixture matrix')
        self.assertIsNone(executor._request_features.get())

    def test_invalid_request_fails_before_any_model_or_network_action(self):
        for item in ({}, {'kind':'audio','text':'x'},{'kind':'message','text':''},
                     {'kind':'url','text':'file:///tmp/a'},{'kind':'message','text':'x','urls':'https://example.test'}):
            with self.subTest(item=item),self.assertRaises(ValueError): analyze(item,lambda *args:self.fail('Model should not run'))

    def test_url_evidence_can_require_review_of_otherwise_benign_message(self):
        calls=[]
        def execute(name,texts):
            calls.append((name,texts))
            return {'model_version':'fictional-test-fixture','predictions':[{'label':'phishing' if name=='url' else 'benign','scores':{}} for _ in texts]}
        result=analyze({'kind':'message','text':'Visit https://example.test/Case?ID=A','include_heads':False},execute)
        self.assertEqual([name for name,_ in calls],['message','url'])
        self.assertEqual(calls[-1][1],['https://example.test/Case?ID=A'])
        self.assertTrue(result['review_required'])
        self.assertFalse(result['network_lookups_performed'])
        self.assertFalse(result['probabilities_calibrated'])

    def test_gujarati_cannot_be_presented_as_validated_benign(self):
        def execute(name,texts): return {'predictions':[{'label':'benign'}]}
        result=analyze({'kind':'message','text':'આ એક પરીક્ષણ સંદેશ છે','include_heads':False},execute)
        self.assertTrue(result['review_required'])
        self.assertTrue(any('Gujarati' in w for w in result['warnings']))

    def test_malformed_embedded_url_is_reported_without_discarding_message_analysis(self):
        calls=[]
        def execute(name,texts):
            calls.append(name)
            return {'predictions':[{'label':'benign'}]}
        result=analyze({'kind':'message','text':'Please check http://example.test:bad/path','include_heads':False},execute)
        self.assertEqual(calls,['message'])
        self.assertTrue(result['review_required'])
        self.assertTrue(any('malformed embedded URL' in w for w in result['warnings']))

    def test_pure_url_batch_is_deduplicated_without_message_classification(self):
        item=validate_request({'kind':'url','text':'https://EXAMPLE.test/Case','urls':['https://example.test/Case']})
        self.assertEqual(item['urls'],['https://example.test/Case'])

    def test_explicit_url_keeps_case_sensitive_query_punctuation(self):
        item=validate_request({'kind':'url','text':'https://example.test/Case?Token=Ab!'} )
        self.assertEqual(item['urls'],['https://example.test/Case?Token=Ab!'])

    def test_quality_rejection_prevents_loading_an_export_even_when_selected(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); bundle=root/'url'/'rejected'; bundle.mkdir(parents=True)
            reviews=root/'quality_reviews'; reviews.mkdir()
            (reviews/'rejected.json').write_text(json.dumps({'deployment_eligible':False}))
            registry=root/'deployment_selection.json'
            registry.write_text(json.dumps({'production_quality_claim':False,
                'classifiers':{name:{'bundle':str(bundle)} for name in ('url','message','email','transcript')}}))
            with self.assertRaisesRegex(ValueError,'Quality-rejected'): PortableExecutor(registry)


if __name__=='__main__': unittest.main()
