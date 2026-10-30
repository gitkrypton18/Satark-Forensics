import hashlib
import tempfile
from pathlib import Path
import unittest
from src.bundles import verify_checksums, predict


class BundleUnitTests(unittest.TestCase):
    def test_rejects_parent_path_before_loading_any_pickle(self):
        with tempfile.TemporaryDirectory(prefix='satark_bundle_test_') as d:
            path=Path(d)
            (path/'checksums.sha256').write_text('0'*64+'  ../outside.joblib\n',encoding='utf-8')
            with self.assertRaisesRegex(ValueError,'plain filenames'):
                verify_checksums(path)

    def test_checksum_mismatch_is_rejected(self):
        with tempfile.TemporaryDirectory(prefix='satark_bundle_test_') as d:
            path=Path(d)
            (path/'pipeline.joblib').write_bytes(b'not a pickle and never loaded')
            (path/'checksums.sha256').write_text('0'*64+'  pipeline.joblib\n',encoding='utf-8')
            with self.assertRaisesRegex(ValueError,'integrity mismatch'):
                verify_checksums(path)

    def test_incomplete_checksum_manifest_is_rejected(self):
        with tempfile.TemporaryDirectory(prefix='satark_bundle_test_') as d:
            path=Path(d)
            (path/'checksums.sha256').write_text('',encoding='utf-8')
            with self.assertRaisesRegex(ValueError,'Required payload'):
                verify_checksums(path)

    def test_invalid_inputs_are_rejected_before_bundle_loading(self):
        for value in ([],[''],[None],'a single string'):
            with self.assertRaises(ValueError):
                predict('does-not-exist',value)


if __name__=='__main__':unittest.main(verbosity=2)
