"""Exercise real serialization/reload and integrity on tiny fictional test fixtures."""
import json
import tempfile
from pathlib import Path
import unittest
import numpy as np
import pandas as pd
from src.features import text_pipeline
from src.training import InferencePipeline, finalize_bundle, write_json
from src.bundles import verify_bundle, load_trusted_bundle
from src.data_audit import file_digest
from src.portable_export import make_portable
from src.final_checks import verify_in_fresh_processes


class ExportContractTests(unittest.TestCase):
    def test_complete_bundle_reloads_including_threshold_and_label_order(self):
        with tempfile.TemporaryDirectory(prefix='satark_export_fixture_') as directory:
            root=Path(directory)
            experiment=root/'experiment'
            experiment.mkdir()
            write_json(experiment/'run_config.json',{'scope':'unit-test fictional fixture; not a project training run'})
            pipeline=text_pipeline('word')
            pipeline.fit(['ordinary friendly greeting','ordinary meeting greeting',
                          'suspicious urgent request','suspicious account request'],
                         ['benign','benign','scam','scam'])
            model=InferencePipeline(pipeline,0.6,'scam','fixture')
            data=pd.DataFrame({'text':['ordinary friendly greeting','suspicious urgent request',
                                       'ordinary meeting greeting','suspicious account request'],
                'target':['benign','scam','benign','scam'],'partition':['val','val','test','test'],
                'source':['fictional-unit-fixture']*4,'language':['English']*4,'origin':['human-authored']*4})
            code=Path(__file__).resolve().parents[1]/'src'
            run={'root':root,'path':experiment,'run_id':'fixture','name':'fixture','task':'message','target':'label',
                 'data':data,'model':model,'positive':'scam','selection':{'selected':'word','scope':'unit fixture'},
                 'validation':{'scope':'unit fixture'},'manifest':{'version':'fictional-unit-fixture'},
                 'pointer':{'version':'fictional-unit-fixture'},'partition_exposure':{'test':'fictional unit fixture'},
                 'code_snapshot':{n:file_digest(code/n) for n in ('training.py','features.py','data_audit.py')}}
            exported=finalize_bundle(run)
            folder=Path(exported['bundle'])
            verified=verify_bundle(folder)
            self.assertEqual(verified['task'],'message')
            loaded=load_trusted_bundle(folder)
            self.assertEqual(loaded.threshold,0.6)
            np.testing.assert_allclose(loaded.predict_proba(data.text.tolist()),model.predict_proba(data.text.tolist()))
            self.assertEqual(loaded.predict(data.text.tolist()).tolist(),model.predict(data.text.tolist()).tolist())
            info=json.loads((folder/'metrics.json').read_text(encoding='utf-8'))
            self.assertEqual(info['partition_exposure']['test'],'fictional unit fixture')
            self.assertTrue(info['reload_predictions_match'])
            portable=make_portable(folder)
            self.assertTrue(portable['verified_outside_repository'])
            self.assertEqual(portable['model_version'],'fixture')
            results=verify_in_fresh_processes(Path(__file__).resolve().parents[2],{'fixture':str(folder)})
            self.assertEqual(results['fixture']['verification']['model_version'],'fixture')


if __name__=='__main__':unittest.main(verbosity=2)
