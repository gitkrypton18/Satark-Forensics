from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import unittest
import numpy as np
from src.media_inference import MediaExtractor,analyze_file


class MediaInferenceTests(unittest.TestCase):
    def test_html_email_is_text_only_preserves_link_target_and_does_not_run_scripts(self):
        with TemporaryDirectory() as directory:
            root=Path(directory); path=root/'sample.eml'
            path.write_text('Subject: Account notice\nContent-Type: text/html; charset=utf-8\n\n<style>hidden CSS</style><script>do_not_execute()</script><a href="https://example.test/check">Verify here</a>',encoding='utf-8')
            with patch('socket.socket.connect',side_effect=AssertionError('Network forbidden')):
                result=MediaExtractor(root).extract(path,'email_file')
            self.assertIn('https://example.test/check',result['text'])
            self.assertNotIn('do_not_execute',result['text'])
            self.assertNotIn('hidden CSS',result['text'])
            self.assertFalse(result['attachments_executed'])
            self.assertFalse(result['remote_content_loaded'])

    def test_empty_extraction_is_not_silently_classified_as_benign(self):
        with TemporaryDirectory() as directory:
            root=Path(directory); path=root/'sample.png'; path.write_bytes(b'fixture')
            extractor=MediaExtractor(root)
            with patch.object(extractor,'extract_image',return_value={'text':''}),self.assertRaisesRegex(ValueError,'No readable content'):
                analyze_file(path,'image',lambda *args:self.fail('Classifier must not run'),extractor)

    def test_silence_is_rejected_before_loading_asr_weights(self):
        with TemporaryDirectory() as directory:
            root=Path(directory); folder=root/'runtime/media_native/Library/bin'; folder.mkdir(parents=True)
            (folder/'ffmpeg.exe').write_bytes(b'not executed fixture')
            extractor=MediaExtractor(root)
            decoded=SimpleNamespace(returncode=0,stdout=np.zeros(16000,dtype='<f4').tobytes(),stderr=b'')
            with patch.object(extractor,'_command',return_value=decoded),self.assertRaisesRegex(ValueError,'No usable audio'):
                extractor.extract_audio('fixture.wav')
            self.assertIsNone(extractor.whisper)

    def test_raw_audio_always_retains_human_review_requirement(self):
        extractor=SimpleNamespace(extract=lambda *a,**kw:{'text':'Your library book is ready.','method':'fictional-asr-test','kind':'audio'})
        def execute(name,texts): return {'model_version':'unit-fixture','predictions':[{'label':'benign','scores':{'benign':1.0}}]}
        result=analyze_file('fixture.wav','audio',execute,extractor)
        self.assertTrue(result['review_required'])
        self.assertEqual(result['media']['kind'],'audio')


    def test_system_tesseract_and_ffmpeg_are_used_when_no_bundled_build_exists(self):
        from unittest.mock import patch
        with TemporaryDirectory() as directory:
            extractor=MediaExtractor(directory)
            with patch('shutil.which',side_effect=lambda name:'/usr/bin/'+name if name in ('tesseract','ffmpeg') else None):
                self.assertEqual(extractor._tool('tesseract'),Path('/usr/bin/tesseract'))
                self.assertEqual(extractor._tool('ffmpeg'),Path('/usr/bin/ffmpeg'))
            with patch('shutil.which',return_value=None):
                self.assertIsNone(extractor._tool('tesseract'))
                with self.assertRaises(FileNotFoundError): extractor.ocr(Path('x.png'))

    def test_a_windows_executable_is_never_used_on_another_platform(self):
        import os
        import types
        from unittest.mock import patch
        import src.media_inference as module
        platform=lambda name:types.SimpleNamespace(name=name,environ=os.environ)  # only this module sees it
        with TemporaryDirectory() as directory:
            folder=Path(directory)/'runtime/media_native/Library/bin'; folder.mkdir(parents=True)
            (folder/'tesseract.exe').write_bytes(b'not executed fixture')
            extractor=MediaExtractor(directory)
            with patch.object(module,'os',platform('posix')),patch('shutil.which',return_value=None):
                self.assertIsNone(extractor._tool('tesseract'))
            with patch.object(module,'os',platform('nt')):
                self.assertEqual(extractor._tool('tesseract'),(folder/'tesseract.exe').resolve())

    # --- QR codes ---------------------------------------------------------------------------

    @staticmethod
    def _executor(calls):
        """Records which classifiers ran and with what, and answers like the real executor."""
        def execute(name,texts):
            calls.append((name,list(texts)))
            labels={'url':'phishing','message':'scam','email':'unwanted','transcript':'scam'}
            return {'model_version':'fixture','predictions':[{'label':labels.get(name,'benign'),'scores':{labels.get(name,'benign'):0.9}} for _ in texts]}
        return execute

    def _analyse_image(self,extracted):
        with TemporaryDirectory() as directory:
            root=Path(directory); path=root/'sample.png'; path.write_bytes(b'fixture')
            extractor=MediaExtractor(root); calls=[]
            with patch.object(extractor,'extract',return_value=extracted):
                return analyze_file(path,'image',self._executor(calls),extractor),calls

    def test_with_qr_appends_payloads_to_the_text_and_records_where_the_text_came_from(self):
        code={'kind':'url','payload':'https://a.example/x'}
        both=MediaExtractor._with_qr({'text':'Scan to claim'},{'status':'ok','codes':[code]},None)
        self.assertEqual(both['text'],'Scan to claim\n\n[QR] https://a.example/x'); self.assertEqual(both['text_source'],'ocr+qr')
        only=MediaExtractor._with_qr({'text':''},{'status':'ok','codes':[code]},None)
        self.assertEqual(only['text'],'[QR] https://a.example/x'); self.assertEqual(only['text_source'],'qr_only')
        none=MediaExtractor._with_qr({'text':'plain text'},{'status':'ok','codes':[]},None)
        self.assertEqual((none['text'],none['text_source']),('plain text','ocr'))

    def test_a_qr_url_is_sent_to_the_url_model_and_the_destination_is_never_opened(self):
        extracted={'text':'Scan to pay\n\n[QR] https://pay.example.test/login','qr':{'status':'ok','codes':[{'kind':'url','payload':'https://pay.example.test/login'}]},'text_source':'ocr+qr'}
        with patch('socket.socket.connect',side_effect=AssertionError('Network forbidden')):
            result,calls=self._analyse_image(extracted)
        self.assertIn(('url',['https://pay.example.test/login']),calls)
        self.assertEqual(result['components']['urls']['predictions'][0]['label'],'phishing')
        self.assertTrue(result['review_required'])
        self.assertTrue(any('destinations were not opened' in w for w in result['warnings']))

    def test_an_unparsable_qr_url_is_kept_as_evidence_but_does_not_break_the_analysis(self):
        extracted={'text':'[QR] http://exa mple:bad','qr':{'status':'ok','codes':[{'kind':'url','payload':'http://[bad'}]},'text_source':'qr_only'}
        result,calls=self._analyse_image(extracted)
        self.assertNotIn('urls',[name for name,_ in calls]); self.assertIn('media',result)

    def test_failed_ocr_with_a_decodable_qr_code_still_analyses_the_code_and_says_so(self):
        extracted={'text':'[QR] https://only.example.test/','qr':{'status':'ok','codes':[{'kind':'url','payload':'https://only.example.test/'}]},
                   'text_source':'qr_only','ocr_error':'RuntimeError'}
        result,_=self._analyse_image(extracted)
        self.assertTrue(any('OCR) failed' in w for w in result['warnings'])); self.assertTrue(result['review_required'])

    def test_unavailable_or_failed_qr_scanning_is_visible_and_requires_review(self):
        for status in ('unavailable','failed'):
            with self.subTest(status=status):
                result,_=self._analyse_image({'text':'Some screenshot text','qr':{'status':status,'reason':'fixture','codes':[]},'text_source':'ocr'})
                self.assertTrue(result['review_required'])
                self.assertTrue(any(f'QR scanning was {status}' in w and 'was not examined' in w for w in result['warnings']))

    def test_a_clean_scan_with_no_codes_adds_no_qr_warning(self):
        result,_=self._analyse_image({'text':'Ordinary text','qr':{'status':'ok','codes':[]},'text_source':'ocr'})
        self.assertFalse(any('QR' in w for w in result['warnings']))

    def test_a_upi_qr_code_becomes_a_payment_indicator(self):
        from src.evidence_signals import enrich_result
        parsed={'payee':'refund.desk@ybl','name':'Refund Desk','amount':'1','currency':'INR','note':None,'merchant_code':None}
        result={'media':{'text':'[QR] upi://pay?pa=refund.desk@ybl','qr':{'status':'ok','codes':[{'kind':'upi_payment','payload':'upi://pay?pa=refund.desk@ybl','parsed':parsed}]}},'warnings':[],'review_required':False}
        with TemporaryDirectory() as directory:
            enriched=enrich_result({'kind':'image','path':'x.png'},result,directory)
        found=[i for i in enriched['observed_indicators'] if i['type']=='qr_upi_payment']
        self.assertEqual([(i['value'],i['detail']['amount']) for i in found],[('refund.desk@ybl','1')])

    def test_email_file_reports_header_findings_as_unverified_claims_and_requires_review(self):
        with TemporaryDirectory() as directory:
            root=Path(directory); path=root/'m.eml'
            lines=['From: "Bank" <a@bank.example>','Reply-To: x@other.example','Subject: Verify',
                   'Authentication-Results: mx.example; spf=fail smtp.mailfrom=a@bank.example','','Please verify your account.','']
            path.write_bytes('\n'.join(lines).encode())
            extractor=MediaExtractor(root)
            result=analyze_file(path,'email_file',self._executor([]),extractor)
        flags={f['code'] for f in result['media']['headers']['flags']}
        self.assertTrue({'reply_to_differs','spf_fail_claimed'}<=flags); self.assertTrue(result['review_required'])
        self.assertTrue(any('not verified' in w for w in result['warnings']))

if __name__=='__main__': unittest.main()
