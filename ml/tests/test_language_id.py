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


if __name__=='__main__': unittest.main()
