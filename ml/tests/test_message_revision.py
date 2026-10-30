import unittest,json
from pathlib import Path
from tempfile import TemporaryDirectory
import pandas as pd
from src.message_revision import NormalizeMessage,indic_tokens,original_label,revision_finalize,overlap_keys
from src.data_audit import file_digest,digest,normalized_text


class MessageRevisionTests(unittest.TestCase):
    def test_indic_combining_marks_survive_word_tokenization(self):
        self.assertEqual(indic_tokens('તમારું ખાતું. आपका बैंक।'),['તમારું','ખાતું','आपका','बैंक'])

    def test_compatibility_unicode_and_negative_contractions_are_consistent(self):
        values=NormalizeMessage().transform(["Ｄｏｎ’ｔ share OTP",'DO NOT SHARE OTP'])
        self.assertEqual(values,['do not share otp','do not share otp'])

    def test_original_label_case_is_supported_but_unknown_labels_fail(self):
        self.assertEqual([original_label(v) for v in ('ham','Spam','Smishing')],['benign','spam','scam'])
        with self.assertRaises(KeyError): original_label('unknown')

    def test_external_evaluation_cannot_run_after_failed_development_gates(self):
        with self.assertRaisesRegex(ValueError,'external source unscored'):
            revision_finalize({'validation':{'development_gates_passed':False}})

    def test_contrast_families_contain_all_classes_and_languages(self):
        seeds=json.loads((Path(__file__).parents[1]/'config/message_contrast_seeds.json').read_text(encoding='utf-8'))
        families={r['family'] for r in seeds['rows']}
        self.assertEqual(len(families),9)
        for family in families:
            rows=[r for r in seeds['rows'] if r['family']==family]
            self.assertEqual({r['label'] for r in rows},{'benign','spam','scam'})
            self.assertTrue(all(set(r['texts'])==set(seeds['languages']) for r in rows))

    def test_overlap_audit_excludes_quarantine_and_rebuilds_tampered_cache(self):
        with TemporaryDirectory() as directory:
            root=Path(directory);(root/'processed').mkdir()
            entries={}
            for name in ('message','transcript','email','url'):
                path=root/(name+'.parquet');pd.DataFrame({'text':[name+' fixture text']}).to_parquet(path,index=False)
                entries[name]={'path':str(path),'sha256':file_digest(path)}
            quarantine=root/'quarantine.csv';quarantine.write_text('reason\nfixture\n')
            entries['quarantine']={'path':str(quarantine),'sha256':file_digest(quarantine)}
            before=overlap_keys(root,{'payloads':entries})
            self.assertIn(digest(normalized_text('message fixture text')),before[0])
            cache=next((root/'processed/overlap_indexes').glob('*.parquet'))
            cache.write_bytes(b'corrupt fixture cache')
            after=overlap_keys(root,{'payloads':entries})
            self.assertEqual(before,after)


if __name__=='__main__': unittest.main()
