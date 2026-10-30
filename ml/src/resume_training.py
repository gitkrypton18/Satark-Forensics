"""Restore interrupted experiment context from pinned sources and immutable data."""
from pathlib import Path
from datetime import datetime,timezone
import json
import shutil
import numpy as np
import pandas as pd
from .data_audit import file_digest,assert_group_disjoint
from .training import write_json


def restore_run(root,run_id):
    root=Path(root); folder=root/'experiments'/run_id
    config=json.loads((folder/'run_config.json').read_text(encoding='utf-8'))
    for name,expected in config['code_snapshot'].items():
        if file_digest(Path(__file__).parent/name)!=expected: raise ValueError('Pinned training source changed: '+name)
    path=root/'processed'/config['dataset_version']/'audit_manifest.json'
    assert file_digest(path)==config['dataset_manifest_sha256']
    manifest=json.loads(path.read_text(encoding='utf-8'))
    payload=manifest['payloads'][config['task']]
    assert file_digest(Path(payload['path']))==payload['sha256']
    data=pd.read_parquet(payload['path']); assert_group_disjoint(data)
    target=config['target']; data=data[data[target].notna()].copy()
    data['target']=data[target].astype(int).astype(str) if target.startswith('social_') else data[target].astype(str)
    task=config['task']; name=task if target=='label' else task+'_'+target
    positive={'url':'phishing','message':'scam','email':'unwanted','transcript':'scam'}[task] if target=='label' else '1' if target.startswith('social_') else None
    result=dict(root=root,path=folder,run_id=run_id,task=task,target=target,name=name,data=data,manifest=manifest,
        pointer={'version':manifest['version'],'manifest':str(path),'manifest_sha256':config['dataset_manifest_sha256']},
        positive=positive,partition_exposure=config['partition_exposure'],code_snapshot=config['code_snapshot'])
    original=folder/'run_config_before_resume.json'
    if not original.exists(): shutil.copy2(folder/'run_config.json',original)
    result['code_snapshot']['resume_training.py']=file_digest(Path(__file__))
    config['code_snapshot']=result['code_snapshot']
    config.setdefault('resumed_at_utc',[]).append(datetime.now(timezone.utc).isoformat())
    write_json(folder/'run_config.json',config)
    print(json.dumps({'restored_run':run_id,'dataset':manifest['version'],'source_and_data_hashes_verified':True},indent=2),flush=True)
    return result


def restore_email_word_selection(run):
    progress_path=run['path']/'word_cv_progress.json'
    progress=json.loads(progress_path.read_text(encoding='utf-8'))
    assert progress['completed_folds']==progress['total_folds']==len(progress['scores'])==5
    folds=pd.read_csv(run['path']/'cv_folds.csv')
    train=run['data'][run['data'].partition=='train']
    assert folds.record_id.tolist()==train.record_id.tolist()
    scores=progress['scores']
    selection={'selected':'word','selection_data':'Completed five-fold grouped training CV; no holdout selection',
        'candidates':{'word':{'fold_macro_f1':scores,'mean_macro_f1':float(np.mean(scores)),'std_macro_f1':float(np.std(scores)),'fold_count':5}},
        'excluded_incomplete_candidate':'word_char did not complete a fold before interruption; resource-heavy character vocabulary on emails up to 4.6M characters. Retain the fully evaluated word baseline before seeing final tests.',
        'cv_progress_sha256':file_digest(progress_path)}
    run['selection']=selection; write_json(run['path']/'selection.json',selection)
    print(json.dumps(selection,indent=2),flush=True)
    return selection


def restore_heads(root,comparison_id):
    root=Path(root); folder=root/'experiments'/comparison_id
    pointer=json.loads((root/'processed/LATEST.json').read_text(encoding='utf-8'))
    assert file_digest(Path(pointer['manifest']))==pointer['manifest_sha256']
    manifest=json.loads(Path(pointer['manifest']).read_text(encoding='utf-8'))
    payload=manifest['payloads']['message']; assert file_digest(Path(payload['path']))==payload['sha256']
    data=pd.read_parquet(payload['path']); train=data[data.partition=='train'].reset_index(drop=True)
    folds=pd.read_csv(folder/'cv_folds.csv')
    assert folds.record_id.tolist()==train.record_id.tolist()
    assert folds.group_id.tolist()==train.group_id.tolist()
    assert not folds.groupby('group_id').fold.nunique().gt(1).any()
    selection=json.loads((folder/'head_selection.json').read_text(encoding='utf-8'))
    assert all(v['candidates'][v['selected']]['fold_count']==5 for v in selection.values())
    result=dict(root=root,path=folder,pointer=pointer,train=train,selection=selection)
    print(json.dumps({'restored_head_comparison':comparison_id,'targets':list(selection),'rows':len(train),'fold_assignments_verified':True},indent=2),flush=True)
    return result


def resume_url_cv(run):
    import time
    from sklearn.model_selection import StratifiedGroupKFold
    from sklearn.metrics import f1_score
    from threadpoolctl import threadpool_limits
    from .url_robust_training import candidate
    train=run['data'][run['data'].partition=='train'].reset_index(drop=True)
    path=run['path']/'scheme_neutral_cv_progress.json'
    progress=json.loads(path.read_text(encoding='utf-8'))
    scores=list(progress['scores'])
    assert len(scores)==progress['completed_folds']<=5 and progress['total_folds']==5
    assert all(np.isfinite(s) and 0<=s<=1 for s in scores)
    assignments=np.full(len(train),-1,dtype=int)
    for fold,(fit,val) in enumerate(StratifiedGroupKFold(n_splits=5,shuffle=True,random_state=42).split(train.text,train.target,train.group_id)):
        assignments[val]=fold
        assert not set(train.iloc[fit].group_id)&set(train.iloc[val].group_id)
        if fold<len(scores):
            print(f'Retained verified completed fold {fold+1}: macro-F1={scores[fold]:.6f}',flush=True)
            continue
        started=time.perf_counter(); model=candidate()
        with threadpool_limits(limits=4):
            model.fit(train.iloc[fit].text.tolist(),train.iloc[fit].target.to_numpy())
            prediction=model.predict(train.iloc[val].text.tolist())
        scores.append(float(f1_score(train.iloc[val].target,prediction,labels=['benign','phishing'],average='macro')))
        print(f'Scheme-neutral fold {fold+1}/5 macro-F1={scores[-1]:.6f}, seconds={time.perf_counter()-started:.1f}',flush=True)
        write_json(path,{'scores':scores,'completed_folds':len(scores),'total_folds':5})
        del model
    pd.DataFrame({'record_id':train.record_id,'group_id':train.group_id,'fold':assignments}).to_csv(run['path']/'cv_folds.csv',index=False)
    result={'selected':'scheme_neutral_char','selection_data':'Predeclared recipe; grouped train-only CV resumed with identical code/data/seed',
        'candidates':{'scheme_neutral_char':{'fold_macro_f1':scores,'mean_macro_f1':float(np.mean(scores)),'std_macro_f1':float(np.std(scores)),'fold_count':5}}}
    run['selection']=result; write_json(run['path']/'selection.json',result)
    print(json.dumps(result,indent=2),flush=True)
    return result
