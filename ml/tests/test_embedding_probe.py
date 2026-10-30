"""Integration checks for the executed, development-only E5 comparison."""
import json
import os
from pathlib import Path
import unittest
import numpy as np
import pandas as pd

ROOT=Path(os.environ.get('SATARK_RESOURCE_ROOT',r'F:\HACKHATHONS\Resources'))


class EmbeddingProbeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        paths=sorted((ROOT/'experiments').glob('e5_development_probe_*/comparison.json'))
        if not paths: raise unittest.SkipTest('No completed development probe')
        cls.path=paths[-1]
        cls.report=json.loads(cls.path.read_text(encoding='utf-8'))

    def test_embedding_rows_are_finite_normalized_and_match_record_order(self):
        samples=pd.read_csv(self.path.parent/'probe_samples.csv')
        vectors=np.load(self.path.parent/'frozen_embeddings.npy',allow_pickle=False)
        self.assertEqual(vectors.shape,(len(samples),384))
        self.assertTrue(np.isfinite(vectors).all())
        np.testing.assert_allclose(np.linalg.norm(vectors,axis=1),1,atol=1e-5)
        roles=samples.probe_role.tolist()
        self.assertEqual(roles,['train']*self.report['training_records']+['val']*self.report['validation_records'])

    def test_comparison_samples_match_frozen_source_and_never_read_final_partitions(self):
        samples=pd.read_csv(self.path.parent/'probe_samples.csv')
        manifest=json.loads(Path(self.report['dataset_manifest']['manifest']).read_text(encoding='utf-8'))
        source=pd.read_parquet(manifest['payloads']['message']['path']).set_index('record_id')
        self.assertTrue(samples.record_id.is_unique)
        actual=source.loc[samples.record_id]
        self.assertEqual(samples.probe_role.tolist(),actual.partition.tolist())
        self.assertEqual(samples.label.tolist(),actual.label.tolist())
        self.assertFalse(set(samples[samples.probe_role=='train'].group_id)&set(samples[samples.probe_role=='val'].group_id))
        self.assertEqual(self.report['encoder']['dimensions'],384)
        self.assertTrue(self.report['encoder']['local_files_only'])


if __name__=='__main__': unittest.main()
