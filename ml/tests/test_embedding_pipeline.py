from pathlib import Path
import json
import os
import unittest
from src.embedding_inference import E5Encoder
from src.data_audit import file_digest


class EmbeddingPipelineTests(unittest.TestCase):
    def test_invalid_inputs_are_rejected_without_loading_or_calling_a_model(self):
        encoder=E5Encoder.__new__(E5Encoder)
        for texts,role in (([], 'query'),([''], 'query'),(['x'],'unknown')):
            with self.subTest(texts=texts,role=role),self.assertRaises(ValueError): encoder.encode(texts,role=role)

    def test_executed_descriptor_matches_source_weights_and_retrieval_contract(self):
        root=Path(os.environ.get('SATARK_RESOURCE_ROOT',r'F:\HACKHATHONS\Resources'))
        path=root/'trained_models/pretrained_components/e5/descriptor.json'
        if not path.exists(): self.skipTest('Embedding pipeline checkpoint not executed yet')
        report=json.loads(path.read_text(encoding='utf-8'))
        self.assertTrue(report['offline_reload_tested'])
        self.assertTrue(report['padding_batch_consistency_tested'])
        self.assertEqual(report['dimensions'],384)
        self.assertEqual(report['max_length'],512)
        self.assertEqual(report['prefixes'],{'query':'query: ','passage':'passage: '})
        self.assertEqual(file_digest(Path(report['model_path'])/'model.safetensors'),report['local_weight_sha256'])
        self.assertEqual(file_digest(Path(__file__).resolve().parents[1]/'src/embedding_inference.py'),report['source_sha256'])


if __name__=='__main__': unittest.main()
