"""Validation-selected research triage blend; no final-set parameter selection."""
from pathlib import Path
import json
import joblib
import numpy as np
from sklearn.base import BaseEstimator,ClassifierMixin
from sklearn.metrics import f1_score
from threadpoolctl import threadpool_limits
from .training import open_run,write_json,metrics,InferencePipeline
from .data_audit import file_digest
from .url_structural import neutral

COMPONENTS=('url_20261030T144535971361Z','url_20261030T173615999952Z')


class URLBlend(ClassifierMixin,BaseEstimator):
    def __init__(self,character_model,structural_model,character_weight=0.5):
        self.character_model=character_model; self.structural_model=structural_model; self.character_weight=character_weight
    @property
    def classes_(self): return self.character_model.classes_
    def predict_proba(self,X):
        if list(self.character_model.classes_)!=list(self.structural_model.classes_): raise ValueError('Component class order mismatch')
        if not 0<=self.character_weight<=1: raise ValueError('Invalid blend weight')
        values=[neutral(v) for v in X]
        return self.character_weight*self.character_model.predict_proba(values)+(1-self.character_weight)*self.structural_model.predict_proba(values)
    def predict(self,X): return self.classes_[self.predict_proba(X).argmax(1)]


def open_blend(root):
    run=open_run(root,'url')
    for name in ('url_ensemble.py','url_structural.py','url_robust_training.py','url_scheme.py'):
        run['code_snapshot'][name]=file_digest(Path(__file__).parent/name)
    models=[]; provenance=[]
    for component in COMPONENTS:
        folder=run['root']/'experiments'/component
        config=json.loads((folder/'run_config.json').read_text(encoding='utf-8'))
        assert config['dataset_manifest_sha256']==run['pointer']['manifest_sha256']
        for name,sha in config['code_snapshot'].items(): assert file_digest(Path(__file__).parent/name)==sha
        pipeline=folder/'development_pipeline.joblib'; models.append(joblib.load(pipeline).pipeline)
        provenance.append({'run_id':component,'pipeline_sha256':file_digest(pipeline),
            'cv':json.loads((folder/'selection.json').read_text(encoding='utf-8'))})
    run['components']=models
    run['component_provenance']=provenance
    path=run['path']/'run_config.json'; config=json.loads(path.read_text(encoding='utf-8'))
    config.update(code_snapshot=run['code_snapshot'],recipe='validation_selected_convex_blend',components=provenance,
        selection='Fixed weight grid [0,.25,.5,.75,1] and threshold .05..95; maximize validation macro-F1 with triage FPR <=10%. No component refitting or external selection.',
        operating_scope='Research review assistance only, not automatic blocking. Earlier strict 2% operating points remain recorded as failures.',
        external_gates={'macro_f1_min':0.85,'false_positive_rate_max':0.10,'protocol_flip_fraction_max':0.0})
    write_json(path,config); print(json.dumps({'run_id':run['run_id'],'components':COMPONENTS,'selection':config['selection']},indent=2),flush=True)
    return run


def select_on_validation(run):
    val=run['data'][run['data'].partition=='val']
    models=run['components']; values=[neutral(v) for v in val.text.tolist()]
    with threadpool_limits(limits=4):
        a=models[0].predict_proba(values); b=models[1].predict_proba(values)
    column=list(models[0].classes_).index('phishing'); actual=val.target.to_numpy(); negative=actual=='benign'
    options=[]; grid=[]
    for weight in (0.0,0.25,0.5,0.75,1.0):
        p=weight*a+(1-weight)*b
        for threshold in np.linspace(0.05,0.95,19):
            predicted=np.where(p[:,column]>=threshold,'phishing','benign')
            score=float(f1_score(actual,predicted,average='macro')); fpr=float(np.mean(predicted[negative]=='phishing'))
            grid.append({'weight':weight,'threshold':float(threshold),'macro_f1':score,'false_positive_rate':fpr})
            if fpr<=0.10: options.append((score,-fpr,-abs(weight-0.5),weight,float(threshold)))
    if not options: raise ValueError('No review-assistance operating point meets the predeclared false-positive limit')
    _,_,_,weight,threshold=max(options)
    blend=URLBlend(models[0],models[1],weight)
    model=InferencePipeline(blend,threshold,'phishing',run['run_id'])
    p=weight*a+(1-weight)*b; predicted=np.where(p[:,column]>=threshold,'phishing','benign')
    result=metrics(actual,predicted,p,model.classes_,'phishing')
    result.update(threshold=threshold,character_weight=weight,untrained_labels=[],
        threshold_selection='Joint weight/threshold fixed-grid validation selection subject to triage FPR <=10%; no calibration or blocking claim.')
    run['model']=model; run['validation']=result
    run['selection']={'selected':'validation_selected_convex_blend','selection_data':'Validation grid; component train-only grouped CV reported separately, not falsely an ensemble CV score.',
        'components':run['component_provenance'],'character_weight':weight,'threshold':threshold}
    write_json(run['path']/'selection.json',run['selection']); write_json(run['path']/'validation_grid.json',grid)
    write_json(run['path']/'validation_metrics.json',result)
    joblib.dump(model,run['path']/'development_pipeline.joblib',compress=3)
    print(json.dumps(result,indent=2),flush=True); return result
