import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from src.language_id import detect_languages
from src.analyze_local import analyze_input


class LanguageTests(unittest.TestCase):
    def test_invalid_language_input_fails_before_a_subprocess(self):
        for item in ([],[''],[1],['x']*101):
            with self.subTest(item=item),patch('subprocess.run',side_effect=AssertionError('Do not execute')):
                with self.assertRaises(ValueError): detect_languages('.',item)

    def test_missing_runtime_is_unavailable_not_an_invented_language(self):
        with TemporaryDirectory() as directory:
            result=detect_languages(Path(directory),['A nonempty message'])
            self.assertEqual(result['status'],'unavailable')
            self.assertEqual(result['predictions'],[])

    def test_unknown_or_unsupported_language_requires_review_without_relabelling(self):
        def execute(name,texts): return {'predictions':[{'label':'benign'}]}
        language={'predictions':[{'status':'detected','language':'fr'}]}
        with TemporaryDirectory() as directory,patch('src.analyze_local.detect_languages',return_value=language):
            result=analyze_input({'kind':'message','text':'Bonjour, ceci est un message.','include_heads':False},directory,execute)
            self.assertEqual(result['components']['message']['predictions'][0]['label'],'benign')
            self.assertTrue(result['review_required'])
            self.assertEqual(result['language_identification'],language)

    def test_language_provider_failure_preserves_classifier_result_and_partial_status(self):
        def execute(name,texts): return {'predictions':[{'label':'benign'}]}
        with TemporaryDirectory() as directory,patch('src.analyze_local.detect_languages',side_effect=RuntimeError('fixture failure')):
            result=analyze_input({'kind':'message','text':'A library notice.','include_heads':False},directory,execute)
            self.assertEqual(result['language_identification']['status'],'failed')
            self.assertIn('message',result['components'])
            self.assertTrue(result['review_required'])


    def test_in_process_fasttext_is_used_when_no_isolated_runtime_exists(self):
        import sys
        import types
        class FakeFast:
            def predict(self,text,k,threshold,errors):
                return [(0.93,'__label__en'),(0.03,'__label__fr'),(0.01,'__label__de')][:k]
        fake=types.SimpleNamespace(load_model=lambda path:types.SimpleNamespace(f=FakeFast()))
        with TemporaryDirectory() as directory:
            model=Path(directory)/'models/language_id/lid.176.ftz'; model.parent.mkdir(parents=True); model.write_bytes(b'fixture')
            with patch.dict(sys.modules,{'fasttext':fake}):
                import src.language_id_worker as worker
                worker._load.cache_clear()
                result=detect_languages(directory,['This is a plain English sentence for testing.'])
            self.assertEqual(result['predictions'][0]['language'],'en')
            self.assertEqual(result['predictions'][0]['status'],'detected')

    def test_text_fasttext_cannot_classify_is_uncertain_not_an_error(self):
        # Found by evaluation: digits-only or symbol-only text makes fastText return no labels, which used to raise IndexError (HTTP 500).
        import sys
        import types
        class FakeFast:
            def predict(self,text,k,threshold,errors):
                return []
        fake=types.SimpleNamespace(load_model=lambda path:types.SimpleNamespace(f=FakeFast()))
        with TemporaryDirectory() as directory:
            model=Path(directory)/'models/language_id/lid.176.ftz'; model.parent.mkdir(parents=True); model.write_bytes(b'fixture')
            with patch.dict(sys.modules,{'fasttext':fake}):
                import src.language_id_worker as worker
                worker._load.cache_clear()
                result=detect_languages(directory,['123456 7890'])
            self.assertEqual(result['predictions'][0]['status'],'uncertain')
            self.assertIsNone(result['predictions'][0]['language'])

if __name__=='__main__': unittest.main()
