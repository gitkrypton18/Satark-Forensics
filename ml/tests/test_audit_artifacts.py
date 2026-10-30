"""Local integration gates for the exact immutable data version used for training."""
import json
import os
from pathlib import Path
import unittest
import pandas as pd
from src.data_audit import verify_saved_version

ROOT=Path(os.environ.get('SATARK_RESOURCE_ROOT',r'F:\HACKHATHONS\Resources'))


@unittest.skipUnless((ROOT/'processed/LATEST.json').is_file(),'No audited data version yet')
class AuditArtifactTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pointer=json.loads((ROOT/'processed/LATEST.json').read_text(encoding='utf-8'))
        cls.manifest=json.loads(Path(cls.pointer['manifest']).read_text(encoding='utf-8'))

    def test_payloads_original_hashes_and_cross_task_partitions(self):
        result=verify_saved_version(ROOT,self.pointer['version'])
        self.assertTrue(result['original_source_hashes_unchanged'])
        self.assertTrue(result['cross_task_text_groups_disjoint'])

    def test_url_external_domains_are_disjoint_from_all_development_domains(self):
        frame=pd.read_parquet(self.manifest['payloads']['url']['path'],columns=['domain','partition','label'])
        development=set(frame[frame.partition.isin(['train','val','test'])].domain)
        external=set(frame[frame.partition=='external'].domain)
        stress=set(frame[frame.partition=='external_phishing'].domain)
        self.assertFalse(development&external)
        self.assertFalse(development&stress)
        self.assertFalse(external&stress)
        stress_rows=frame[frame.partition=='external_phishing']
        if len(stress_rows):
            self.assertEqual(set(stress_rows.label),{'phishing'})

    def test_quarantine_and_minimum_group_support_are_explicit(self):
        quarantined=pd.read_csv(self.manifest['payloads']['quarantine']['path'])
        self.assertEqual(len(quarantined),self.manifest['rejected_rows'])
        self.assertEqual(len(quarantined),sum(s['rejected'] for s in self.manifest['source_reports']))
        self.assertTrue(quarantined.reason.notna().all())
        for task in ('url','message','email','transcript'):
            frame=pd.read_parquet(self.manifest['payloads'][task]['path'],columns=['group_id','partition','label'])
            self.assertTrue({'train','val','test'}<=set(frame.partition))
            counts=frame[frame.partition=='train'].groupby('label').group_id.nunique()
            self.assertGreaterEqual(int(counts.min()),5,f'{task}: cannot support five folds')


if __name__=='__main__':unittest.main(verbosity=2)
