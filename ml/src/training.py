"""Bounded, reproducible baseline selection and versioned Python inference bundles."""
from __future__ import annotations
import hashlib
import importlib.metadata
import json
import platform
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, ClassifierMixin
from sklearn.metrics import (accuracy_score, average_precision_score, brier_score_loss,
                             classification_report, confusion_matrix, f1_score, log_loss)
from sklearn.model_selection import StratifiedGroupKFold
from threadpoolctl import threadpool_limits

from .data_audit import assert_group_disjoint, file_digest
from .features import text_pipeline, url_pipeline


def write_json(path: Path, value):
    path.write_text(json.dumps(value,indent=2,ensure_ascii=False,allow_nan=False),encoding='utf-8')


class InferencePipeline(ClassifierMixin, BaseEstimator):
    """A fitted feature/classifier pipeline with an explicit validation-set threshold.

    Load only trusted local joblib files. Scores are not asserted calibrated.
    """
    def __init__(self, pipeline, threshold=0.5, positive_label=None, model_version='unknown'):
        self.pipeline = pipeline
        self.threshold = threshold
        self.positive_label = positive_label
        self.model_version = model_version

    @property
    def classes_(self):
        return self.pipeline.classes_

    def predict_proba(self, X):
        return self.pipeline.predict_proba(X)

    def predict(self, X):
        probabilities = self.predict_proba(X)
        if len(self.classes_) == 2 and self.positive_label is not None:
            positive = list(self.classes_).index(self.positive_label)
            negative = 1-positive
            return np.where(probabilities[:,positive] >= self.threshold,
                            self.classes_[positive], self.classes_[negative])
        return self.classes_[probabilities.argmax(axis=1)]


def threshold_on_validation(labels, probabilities, classes, positive_label):
    if len(classes) != 2 or positive_label not in classes or len(set(labels)) < 2:
        return 0.5
    column = list(classes).index(positive_label)
    negative = classes[1-column]
    candidates = []
    for threshold in np.linspace(0.05,0.95,19):
        prediction = np.where(probabilities[:,column]>=threshold,positive_label,negative)
        score = f1_score(labels,prediction,labels=list(classes),average='macro',zero_division=0)
        candidates.append((float(score),-abs(float(threshold)-0.5),float(threshold)))
    return max(candidates)[2]


def metrics(labels, predictions, probabilities, classes, positive_label=None):
    classes = list(classes)
    loss_order=np.argsort(np.asarray(classes,dtype=str))
    result = {'records':len(labels),'accuracy':float(accuracy_score(labels,predictions)),
        'macro_f1':float(f1_score(labels,predictions,labels=classes,average='macro',zero_division=0)),
        'classification_report':classification_report(labels,predictions,labels=classes,output_dict=True,zero_division=0),
        'confusion_matrix':confusion_matrix(labels,predictions,labels=classes).tolist(),
        'class_order':classes,'log_loss':float(log_loss(labels,probabilities[:,loss_order],labels=np.asarray(classes)[loss_order])),
        'probabilities_calibrated':False}
    result['one_vs_rest_pr_auc']={str(label):float(average_precision_score(np.asarray(labels)==label,probabilities[:,i]))
        if (np.asarray(labels)==label).any() and (np.asarray(labels)!=label).any() else None
        for i,label in enumerate(classes)}
    predicted_columns = np.array([classes.index(str(label)) for label in predictions])
    confidence = probabilities[np.arange(len(predictions)),predicted_columns]
    correct = np.asarray(predictions)==np.asarray(labels)
    bin_ids = np.minimum((confidence*10).astype(int),9)
    result['expected_calibration_error_10_bins'] = float(sum(
        mask.mean()*abs(correct[mask].mean()-confidence[mask].mean())
        for bin_id in range(10)
        if (mask:=(bin_ids==bin_id)).any()))
    if len(classes)==2 and positive_label in classes:
        actual = np.asarray(labels)==positive_label
        column = classes.index(positive_label)
        result['positive_label'] = positive_label
        result['pr_auc_average_precision'] = float(average_precision_score(actual,probabilities[:,column])) if actual.any() and (~actual).any() else None
        result['brier_score'] = float(brier_score_loss(actual,probabilities[:,column]))
        negatives = ~actual
        result['false_positive_rate'] = float(np.mean(np.asarray(predictions)[negatives]==positive_label)) if negatives.any() else None
    return result


def open_run(resource_root: str | Path, task: str, *, target: str='label') -> dict:
    root = Path(resource_root)
    pointer = json.loads((root/'processed/LATEST.json').read_text(encoding='utf-8'))
    assert file_digest(Path(pointer['manifest'])) == pointer['manifest_sha256']
    manifest = json.loads(Path(pointer['manifest']).read_text(encoding='utf-8'))
    payload = manifest['payloads'][task]
    assert file_digest(Path(payload['path'])) == payload['sha256']
    frame = pd.read_parquet(payload['path'])
    assert_group_disjoint(frame)
    if target not in frame:
        raise ValueError('Target not available')
    frame = frame[frame[target].notna()].copy()
    frame['target'] = frame[target].astype(int).astype(str) if target.startswith('social_') else frame[target].astype(str)
    if frame[frame.partition=='train'].target.nunique()<2:
        raise ValueError('Fewer than two training classes')
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    name = task if target=='label' else task+'_'+target
    run_id = name+'_'+stamp
    path = root/'experiments'/run_id
    path.mkdir(parents=True,exist_ok=False)
    positive = {'url':'phishing','message':'scam','transcript':'scam','email':'unwanted'}[task] if target=='label' else '1' if target.startswith('social_') else None
    result = dict(root=root, task=task, target=target, name=name, run_id=run_id, path=path,
                  data=frame, manifest=manifest, pointer=pointer, positive=positive)
    result['code_snapshot']={name:file_digest(Path(__file__).parent/name)
                             for name in ('training.py','features.py','data_audit.py')}
    result['partition_exposure']=manifest.get('partition_exposure',{}).get(task,{
        'test':'Reserved task holdout; source/annotation limitations remain.',
        'external':'Disjoint source/group holdout where available; see dataset manifest.'})
    write_json(path/'run_config.json',dict(run_id=run_id,task=task,target=target,seed=42,
        dataset_version=manifest['version'],dataset_manifest_sha256=pointer['manifest_sha256'],
        class_weight='balanced',selection='mean development grouped-CV macro F1',
        final_test_used_for_selection=False,threads=4,code_snapshot=result['code_snapshot'],
        partition_exposure=result['partition_exposure']))
    print(json.dumps({'run_id':run_id,'target':target,'partitions':frame.groupby('partition').target.value_counts().to_string()},indent=2),flush=True)
    return result


def _candidate(task, kind):
    return url_pipeline(kind) if task=='url' else text_pipeline(kind)


def compare_candidates(run: dict) -> dict:
    train = run['data'][run['data'].partition=='train'].copy()
    labels = sorted(train.target.unique())
    support = train.groupby('target').group_id.nunique()
    n_splits = min(5,int(support.min()))
    if n_splits<2:
        raise ValueError('Insufficient independent groups for cross-validation; target remains unsupported')
    cv = StratifiedGroupKFold(n_splits=n_splits,shuffle=True,random_state=42)
    folds = list(cv.split(train.text,train.target,train.group_id))
    assignments = np.full(len(train),-1,dtype=int)
    for fold, (fit,validation) in enumerate(folds):
        assert not set(train.iloc[fit].group_id)&set(train.iloc[validation].group_id)
        assert set(train.iloc[fit].target)==set(labels), 'A CV training fold lacks a class'
        assignments[validation] = fold
    pd.DataFrame({'record_id':train.record_id,'group_id':train.group_id,'fold':assignments}).to_csv(run['path']/'cv_folds.csv',index=False)
    kinds = ['logistic','hist_gradient_boosting','char_tfidf'] if run['task']=='url' else ['word','word_char']
    results = {}
    for kind in kinds:
        scores=[]
        for fold,(fit,validation) in enumerate(folds):
            started=time.perf_counter()
            model = _candidate(run['task'],kind)
            with threadpool_limits(limits=4):
                model.fit(train.iloc[fit].text.tolist(),train.iloc[fit].target.to_numpy())
                predicted=model.predict(train.iloc[validation].text.tolist())
            score=float(f1_score(train.iloc[validation].target,predicted,labels=labels,average='macro',zero_division=0))
            scores.append(score)
            print(f'{kind} fold {fold+1}/{n_splits}: macro-F1={score:.5f}, seconds={time.perf_counter()-started:.1f}',flush=True)
            write_json(run['path']/f'{kind}_cv_progress.json',{'scores':scores,'completed_folds':len(scores),'total_folds':n_splits})
            del model
        results[kind]={'fold_macro_f1':scores,'mean_macro_f1':float(np.mean(scores)),
                       'std_macro_f1':float(np.std(scores)),'fold_count':n_splits}
    chosen=max(kinds,key=lambda kind:results[kind]['mean_macro_f1'])
    run['selection']={'candidates':results,'selected':chosen,'selection_data':'train CV only'}
    write_json(run['path']/'selection.json',run['selection'])
    print(json.dumps(run['selection'],indent=2),flush=True)
    return run['selection']


def fit_and_validate(run: dict) -> dict:
    data=run['data']
    train=data[data.partition=='train']
    validation=data[data.partition=='val']
    if validation.empty:
        raise ValueError('No validation data; cannot silently use final test')
    model=_candidate(run['task'],run['selection']['selected'])
    started=time.perf_counter()
    with threadpool_limits(limits=4):
        model.fit(train.text.tolist(),train.target.to_numpy())
        probabilities=model.predict_proba(validation.text.tolist())
    missing=set(data.target)-set(model.classes_)
    threshold=threshold_on_validation(validation.target.to_numpy(),probabilities,model.classes_,run['positive'])
    wrapped=InferencePipeline(model,threshold,run['positive'],run['run_id'])
    predicted=wrapped.predict(validation.text.tolist())
    result=metrics(validation.target.to_numpy(),predicted,probabilities,wrapped.classes_,run['positive'])
    result.update(threshold=threshold,untrained_labels=sorted(missing),fit_seconds=time.perf_counter()-started,
                  threshold_selection='validation macro-F1 over fixed grid; no probability calibration claimed')
    run['model']=wrapped
    run['validation']=result
    joblib.dump(wrapped,run['path']/'development_pipeline.joblib',compress=3)
    write_json(run['path']/'validation_metrics.json',result)
    errors=validation.loc[np.asarray(predicted)!=validation.target.to_numpy(),
                          ['record_id','source','language','target']].copy()
    errors['predicted']=np.asarray(predicted)[np.asarray(predicted)!=validation.target.to_numpy()]
    errors.to_csv(run['path']/'validation_errors_ids_only.csv',index=False)
    print(json.dumps(result,indent=2),flush=True)
    return result


def finalize_bundle(run: dict) -> dict:
    """Evaluate untouched holdouts after freezing choices; do not tune on results."""
    for name,expected in run['code_snapshot'].items():
        assert file_digest(Path(__file__).parent/name)==expected, 'Training source changed during run: '+name
    model=run['model']
    data=run['data']
    results={}
    with threadpool_limits(limits=4):
        for partition in ('test','external','external_phishing'):
            holdout=data[data.partition==partition]
            if holdout.empty:
                results[partition]={'records':0,'status':'no disjoint data available'}
                continue
            probabilities=model.predict_proba(holdout.text.tolist())
            predictions=model.predict(holdout.text.tolist())
            result=metrics(holdout.target.to_numpy(),predictions,probabilities,model.classes_,run['positive'])
            result['slices']={}
            for field in ('source','language','origin'):
                values=holdout[field].fillna('unknown').astype(str).to_numpy()
                result['slices'][field]={}
                for value in sorted(set(values)):
                    mask=values==value
                    actual=holdout.target.to_numpy()[mask]
                    guessed=predictions[mask]
                    present=sorted(set(actual))
                    result['slices'][field][value]={'records':int(mask.sum()),'macro_f1':float(f1_score(
                        actual,guessed,labels=list(model.classes_),average='macro',zero_division=0)),
                        'present_class_macro_f1':float(f1_score(actual,guessed,labels=present,average='macro',zero_division=0)),
                        'classification_report':classification_report(actual,guessed,labels=list(model.classes_),output_dict=True,zero_division=0),
                        'unsupported_labels_in_slice':sorted(set(model.classes_)-set(present))}
            results[partition]=result
    folder=run['root']/'trained_models'/run['name']/run['run_id']
    folder.mkdir(parents=True,exist_ok=False)
    write_json(folder/'status.json',{'state':'building','model_artifact_ready':False})
    joblib.dump(model,folder/'pipeline.joblib',compress=3)
    loaded=joblib.load(folder/'pipeline.joblib')
    samples=data[data.partition=='val'].text.head(20).tolist()
    with threadpool_limits(limits=4):
        np.testing.assert_allclose(loaded.predict_proba(samples),model.predict_proba(samples),rtol=1e-7,atol=1e-8)
        assert loaded.predict(samples).tolist()==model.predict(samples).tolist()
        started=time.perf_counter()
        loaded.predict(samples)
        elapsed=time.perf_counter()-started
    all_metrics={'selection':run['selection'],'validation':run['validation'],'final_holdouts':results,
                 'partition_exposure':run['partition_exposure'],
                 'reload_predictions_match':True,'latency_batch_records':len(samples),'latency_batch_seconds':elapsed}
    write_json(folder/'metrics.json',all_metrics)
    write_json(folder/'labels.json',{'class_order':list(model.classes_),'task':run['task'],'target':run['target'],
        'meaning':'Source-labelled unsolicited/spam/phishing mixture, not verified financial fraud' if run['task']=='email' else
                  'Benign, general spam, and specific scam kept separate' if run['task']=='message' and run['target']=='label' else
                  'See target definitions in model_card.md and dataset manifest'})
    write_json(folder/'thresholds.json',{'positive_label':run['positive'],'threshold':model.threshold,
                                       'calibrated_probabilities':False,'selection_partition':'val'})
    write_json(folder/'data_manifest.json',run['pointer'])
    write_json(folder/'training_config.json',json.loads((run['path']/'run_config.json').read_text(encoding='utf-8')))
    packages=('numpy','pandas','scipy','scikit-learn','joblib','tldextract','threadpoolctl')
    versions={p:importlib.metadata.version(p) for p in packages}
    (folder/'environment.txt').write_text('Python '+platform.python_version()+'\n'+
        '\n'.join(p+'=='+v for p,v in versions.items())+'\n',encoding='utf-8')
    source=Path(__file__).parent
    write_json(folder/'code_manifest.json',run['code_snapshot'])
    (folder/'model_card.md').write_text(f'''# {run['name']} baseline\n\nRun: {run['run_id']}\nData version: {run['manifest']['version']}\nTarget: {run['target']}\n\nSelected by grouped development CV; threshold selected on validation only. Holdout exposure/provenance: {json.dumps(run['partition_exposure'])}. Previously observed legacy-source diagnostic results must not be called new independent tests. Preprocessing and decision threshold are embedded in pipeline.joblib. Importable ml/src package and the recorded compatible environment are required. Load trusted local artifacts only.\n\nThis is a research baseline, not validated real-world investigative accuracy. Source labels may be synthetic/noisy. Duplicate grouping is heuristic; broad independent Gujarati, screenshot, audio, and campaign benchmarks are absent. Probabilities are not claimed calibrated. General spam is not confirmed financial fraud. Rare/absent categories and untrained labels are recorded in metrics. Known sources and class prevalence differ from deployment. No legal guilt or campaign confirmation is inferred.\n''',encoding='utf-8')
    write_json(folder/'status.json',{'state':'evaluated_baseline','model_artifact_ready':True,
                                    'independent_real_world_validation':False,'reload_predictions_match':True})
    (folder/'checksums.sha256').write_text('\n'.join(file_digest(p)+'  '+p.name for p in sorted(folder.iterdir()) if p.is_file())+'\n',encoding='utf-8')
    run['bundle']=str(folder)
    summary={'bundle':str(folder),'run_id':run['run_id'],'reload_predictions_match':True,
             'holdouts':{p:{k:v[k] for k in ('records','accuracy','macro_f1') if k in v} for p,v in results.items()}}
    write_json(run['path']/'finalization.json',summary)
    print(json.dumps(summary,indent=2),flush=True)
    return summary
