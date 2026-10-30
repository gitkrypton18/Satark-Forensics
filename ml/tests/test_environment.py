"""Environment-checkpoint contracts; not classifier performance tests."""
import importlib.util
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch

import nbformat
from src.environment import inspect_environment

REPO = Path(__file__).resolve().parents[2]
ROOT = Path(os.environ.get('SATARK_RESOURCE_ROOT', r'F:\HACKHATHONS\Resources'))


class EnvironmentUnitTests(unittest.TestCase):
    def test_missing_resource_root_is_rejected_before_import_or_training(self):
        with patch.object(Path, 'resolve', side_effect=FileNotFoundError('missing resource root')):
            with self.assertRaises(FileNotFoundError):
                inspect_environment('nonexistent')

    def test_notebook_is_valid_and_does_not_install_or_train(self):
        path = REPO/'ml/notebooks/00_environment_and_inventory.ipynb'
        nb = nbformat.read(path, as_version=4)
        nbformat.validate(nb)
        source = '\n'.join(c.source for c in nb.cells if c.cell_type == 'code')
        self.assertIn('inspect_environment', source)
        self.assertNotIn('pip install', source)
        self.assertNotIn('.fit(', source)


@unittest.skipUnless((ROOT/'datasets').is_dir(), 'Local resources are required for checkpoint integration tests')
class ExecutedCheckpointTests(unittest.TestCase):
    def test_all_code_cells_executed_in_order_without_error_outputs(self):
        nb = nbformat.read(REPO/'ml/notebooks/00_environment_and_inventory.ipynb', as_version=4)
        code = [cell for cell in nb.cells if cell.cell_type == 'code']
        self.assertEqual([cell.execution_count for cell in code], list(range(1, len(code)+1)))
        self.assertFalse(any(o.output_type == 'error' for cell in code for o in cell.outputs))
        output = '\n'.join(o.get('text', '') for cell in code for o in cell.outputs)
        self.assertIn('Data files: 20', output)
        self.assertIn("'shape': [2, 384]", output)

    def test_saved_environment_report_matches_current_resources_and_encoder_contract(self):
        reports = sorted((ROOT/'experiments/environment').glob('environment_*.json'))
        self.assertTrue(reports)
        result = json.loads(reports[-1].read_text(encoding='utf-8'))
        self.assertEqual(Path(result['resource_root']), ROOT.resolve())
        self.assertEqual(len(result['data_files']), 20)
        self.assertTrue(all((ROOT/item['path']).is_file() and item['bytes'] > 0
                            for item in result['data_files']))
        self.assertEqual(result['encoder_check']['status'], 'passed')
        self.assertTrue(result['encoder_check']['offline'])
        self.assertEqual(result['encoder_check']['shape'], [2, 384])
        self.assertTrue(all(abs(norm-1.0)<1e-5 for norm in result['encoder_check']['norms']))
        self.assertEqual(result['classical_runtime_smoke']['status'], 'passed')


if __name__ == '__main__':
    unittest.main(verbosity=2)
