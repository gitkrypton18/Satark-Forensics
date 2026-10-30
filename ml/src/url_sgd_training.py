"""Source-balanced, scheme-neutral URL models with fixed unlearned hashing features."""
from pathlib import Path
import json
import time
import joblib
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator,TransformerMixin
from sklearn.feature_extraction.text import HashingVectorizer
from sklearn.pipeline import Pipeline,FeatureUnion
from sklearn.linear_model import SGDClassifier
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.metrics import f1_score
from threadpoolctl import threadpool_limits
from .training import open_run,write_json,metrics,InferencePipeline,finalize_bundle
from .data_audit import file_digest
from .url_structural import neutral


class URLNormalize(BaseEstimator,TransformerMixin):
    def fit(self,X,y=None): return self
    def transform(self,X): return [neutral(value) for value in X]


def features():
    return Pipeline([('normalize',URLNormalize()),('hash',FeatureUnion([
        ('char',HashingVectorizer(analyzer='char',ngram_range=(3,5),n_features=2**18,alternate_sign=False,norm='l2',dtype=np.float32)),
        ('word',HashingVectorizer(token_pattern=r'(?u)\b[a-zA-Z]{2,}\b',n_features=2**16,alternate_sign=False,norm='l2',dtype=np.float32))]))])


def estimator(alpha):
    return SGDClassifier(loss='log_loss',alpha=alpha,max_iter=100,tol=.005,n_iter_no_change=5,
        average=True,random_state=42,early_stopping=False)


def source_weights(frame):
    if frame.target.nunique()!=2: raise ValueError('Two training classes required')
    counts=frame.groupby(['source','target']).target.transform('size').to_numpy(dtype=np.float32)
    sources=frame.target.map(frame.groupby('target').source.nunique()).to_numpy(dtype=np.float32)
    return np.asarray(len(frame)/(2*sources*counts),dtype=np.float32)


def open_source_run(root):
    run=open_run(root,'url')
    for name in ('url_sgd_training.py','url_source_balanced.py','url_structural.py'):
        run['code_snapshot'][name]=file_digest(Path(__file__).parent/name)
    path=run['path']/'run_config.json'; config=json.loads(path.read_text(encoding='utf-8'))
    config.update(code_snapshot=run['code_snapshot'],recipe='source_balanced_hash_char_word_sgd',
        selection='Two predeclared alpha values 1e-5 and 1e-6, mean five-fold domain-grouped CV macro-F1. Threshold validation only; no new author-source outcome read.',
        training_weights='Equal total class weight, equal source contribution within class; computed on each training fold only. Source/target metadata are not model features.',
        features='Fixed unlearned char3-5 hashing 2^18 and word hashing 2^16, alternate_sign false, L2 normalization; protocol normalized.',
        license_scope='Research/non-commercial training includes sampled DeepURLBench CC BY-NC data. New URL-Phish source remains evaluation only.',
        external_gates={'macro_f1_min':.85,'false_positive_rate_max':.10,'protocol_flip_fraction_max':0.0})
    write_json(path,config); print(json.dumps({'run_id':run['run_id'],'recipe':config['recipe'],'selection':config['selection']},indent=2),flush=True)
    return run


def source_cv(run):
    train=run['data'][run['data'].partition=='train'].reset_index(drop=True)
    transform=features(); started=time.perf_counter(); X=transform.transform(train.text.tolist())
    print(f'Fixed unlearned hash features {X.shape}, nnz={X.nnz}, seconds={time.perf_counter()-started:.1f}',flush=True)
    folds=list(StratifiedGroupKFold(n_splits=5,shuffle=True,random_state=42).split(train.text,train.target,train.group_id))
    assignments=np.full(len(train),-1,dtype=int); results={}
    for fold,(fit,val) in enumerate(folds):
        assert not set(train.iloc[fit].group_id)&set(train.iloc[val].group_id)
        assignments[val]=fold
    pd.DataFrame({'record_id':train.record_id,'group_id':train.group_id,'fold':assignments}).to_csv(run['path']/'cv_folds.csv',index=False)
    for alpha in (1e-5,1e-6):
        scores=[]
        for fold,(fit,val) in enumerate(folds):
            model=estimator(alpha); started=time.perf_counter()
            with threadpool_limits(limits=4):
                model.fit(X[fit],train.iloc[fit].target.to_numpy(),sample_weight=source_weights(train.iloc[fit]))
                guessed=model.predict(X[val])
            scores.append(float(f1_score(train.iloc[val].target,guessed,average='macro')))
            print(f'Source-balanced alpha={alpha} fold {fold+1}/5 macro-F1={scores[-1]:.6f}, iterations={model.n_iter_}, seconds={time.perf_counter()-started:.1f}',flush=True)
            write_json(run['path']/('alpha_'+str(alpha)+'_cv_progress.json'),{'scores':scores,'completed_folds':len(scores),'total_folds':5})
        results[str(alpha)]={'fold_macro_f1':scores,'mean_macro_f1':float(np.mean(scores)),'std_macro_f1':float(np.std(scores)),'fold_count':5}
    selected=max(results,key=lambda name:results[name]['mean_macro_f1'])
    run['selection']={'selected':selected,'candidates':results,'selection_data':'Grouped training CV only'}
    write_json(run['path']/'selection.json',run['selection']); print(json.dumps(run['selection'],indent=2),flush=True)
    return run['selection']


def source_fit_validation(run):
    train=run['data'][run['data'].partition=='train']; val=run['data'][run['data'].partition=='val']
    transform=features(); model=estimator(float(run['selection']['selected'])); started=time.perf_counter()
    with threadpool_limits(limits=4):
        X=transform.transform(train.text.tolist()); model.fit(X,train.target.to_numpy(),sample_weight=source_weights(train))
        p=model.predict_proba(transform.transform(val.text.tolist()))
    col=list(model.classes_).index('phishing'); actual=val.target.to_numpy(); negative=actual=='benign'; options=[]
    for threshold in np.linspace(.05,.95,19):
        guessed=np.where(p[:,col]>=threshold,'phishing','benign'); fpr=float(np.mean(guessed[negative]=='phishing'))
        if fpr<=.10: options.append((float(f1_score(actual,guessed,average='macro')),-fpr,float(threshold)))
    if not options: raise ValueError('No validation threshold meets triage false-positive limit')
    threshold=max(options)[2]; pipeline=Pipeline([('features',transform),('classifier',model)])
    wrapped=InferencePipeline(pipeline,threshold,'phishing',run['run_id'])
    guessed=np.where(p[:,col]>=threshold,'phishing','benign')
    result=metrics(actual,guessed,p,model.classes_,'phishing')
    result.update(threshold=threshold,fit_seconds=time.perf_counter()-started,iterations=int(model.n_iter_),untrained_labels=[],
        threshold_selection='Validation macro-F1 on fixed grid with triage FPR <=10%; no external tuning.')
    run['model']=wrapped; run['validation']=result
    write_json(run['path']/'validation_metrics.json',result); joblib.dump(wrapped,run['path']/'development_pipeline.joblib',compress=3)
    print(json.dumps(result,indent=2),flush=True); return result


def source_finalize(run,stress):
    summary=finalize_bundle(run); folder=Path(summary['bundle'])
    with (folder/'model_card.md').open('a',encoding='utf-8') as f:
        f.write('\nTraining includes sampled DeepURLBench CC BY-NC 4.0 material. This model is restricted to research/non-commercial use pending a full rights review. URL-Phish DOI 10.17632/65z9twcx3r.2 is a fresh domain-excluded author-source holdout under CC BY 4.0; do not train or tune against its scored outcome. Historical URL failures remain preserved.\n')
    (folder/'checksums.sha256').write_text('\n'.join(file_digest(p)+'  '+p.name for p in sorted(folder.iterdir()) if p.is_file() and p.name!='checksums.sha256')+'\n',encoding='utf-8')
    report=json.loads((folder/'metrics.json').read_text(encoding='utf-8')); external=report['final_holdouts']['external']
    passed=external['macro_f1']>=.85 and external['false_positive_rate']<=.10 and stress['overall_flip_fraction']==0
    review={'run_id':run['run_id'],'deployment_eligible':passed,'decision':'research_pipeline_eligible' if passed else 'rejected_for_deployment',
        'production_quality_claim':False,'external_macro_f1':external['macro_f1'],'external_false_positive_rate':external['false_positive_rate'],
        'validation_protocol_flip_fraction':stress['overall_flip_fraction'],'external_exposure':run['partition_exposure']['external'],
        'license_scope':'Research/non-commercial only; training includes CC BY-NC DeepURLBench.',
        'limits':'Uncalibrated lexical URL model, source-labelled historical examples; no live page/DNS or broad current deployment validation.'}
    directory=run['root']/'trained_models/quality_reviews'; directory.mkdir(exist_ok=True)
    write_json(directory/(run['run_id']+'.json'),review); print(json.dumps(review,indent=2),flush=True); return review
