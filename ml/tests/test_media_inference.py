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

if __name__=='__main__': unittest.main()
