"""Shared fold-local vectorization for intent and five social-engineering heads."""
from __future__ import annotations
import json
from datetime import datetime, timezone
from pathlib import Path
import time
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.multioutput import MultiOutputClassifier
from threadpoolctl import threadpool_limits
from .data_audit import SOCIAL, file_digest
from .features import text_pipeline
from .training import open_run, write_json

TARGETS=('intent',)+tuple('social_'+key for key in SOCIAL)


def open_head_comparison(resource_root: str | Path) -> dict:
    root=Path(resource_root)
    pointer=json.loads((root/'processed/LATEST.json').read_text(encoding='utf-8'))
    assert file_digest(Path(pointer['manifest']))==pointer['manifest_sha256']
    manifest=json.loads(Path(pointer['manifest']).read_text(encoding='utf-8'))
    path=Path(manifest['payloads']['message']['path'])
    assert file_digest(path)==manifest['payloads']['message']['sha256']
    frame=pd.read_parquet(path)
    train=frame[frame.partition=='train'].copy().reset_index(drop=True)
    for target in TARGETS:
        labels=train[target].astype(str)
        if int(train.assign(target=labels).groupby('target').group_id.nunique().min())<5:
            raise ValueError('Insufficient distinct groups for five-fold target: '+target)
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    output=root/'experiments'/('message_heads_'+stamp)
    output.mkdir(parents=True,exist_ok=False)
    result=dict(root=root,train=train,pointer=pointer,path=output)
    print(json.dumps({'path':str(output),'train_records':len(train),'targets':TARGETS,
                     'policy':'Five grouped folds stratified by coarse message label; vectorizer fits within fold.'},indent=2),flush=True)
    return result


def compare_heads(context: dict) -> dict:
    train=context['train']
    folds=list(StratifiedGroupKFold(n_splits=5,shuffle=True,random_state=42).split(train.text,train.label,train.group_id))
    assignments=np.full(len(train),-1,dtype=int)
    for i,(fit,val) in enumerate(folds):
        assert not set(train.iloc[fit].group_id)&set(train.iloc[val].group_id)
        assignments[val]=i
    pd.DataFrame({'record_id':train.record_id,'group_id':train.group_id,'fold':assignments}).to_csv(context['path']/'cv_folds.csv',index=False)
    results={target:{} for target in TARGETS}
    for kind in ('word','word_char'):
        scores={target:[] for target in TARGETS}
        for fold,(fit,val) in enumerate(folds):
            started=time.perf_counter()
            vectorizer=text_pipeline(kind).named_steps['tfidf']
            with threadpool_limits(limits=4):
                X=vectorizer.fit_transform(train.iloc[fit].text.tolist())
                V=vectorizer.transform(train.iloc[val].text.tolist())
                intent=LogisticRegression(C=2,class_weight='balanced',max_iter=300,tol=1e-3,random_state=42)
                assert set(train.iloc[fit].intent)==set(train.intent)
                intent.fit(X,train.iloc[fit].intent)
                prediction=intent.predict(V)
                scores['intent'].append(float(f1_score(train.iloc[val].intent,prediction,
                                           labels=sorted(train.intent.unique()),average='macro',zero_division=0)))
                columns=['social_'+key for key in SOCIAL]
                Y=train[columns].astype(int).to_numpy()
                for i in range(len(columns)):
                    assert set(Y[fit,i])=={0,1}
                social=MultiOutputClassifier(LogisticRegression(C=2,class_weight='balanced',max_iter=300,tol=1e-3,random_state=42),n_jobs=1)
                social.fit(X,Y[fit])
                prediction=social.predict(V)
                for i,target in enumerate(columns):
                    scores[target].append(float(f1_score(Y[val,i],prediction[:,i],labels=[0,1],average='macro',zero_division=0)))
            print(f'{kind} shared-head fold {fold+1}/5, seconds={time.perf_counter()-started:.1f}: '+
                  json.dumps({t:round(s[-1],5) for t,s in scores.items()}),flush=True)
            write_json(context['path']/(kind+'_cv_progress.json'),scores)
            del X,V,vectorizer,intent,social
        for target in TARGETS:
            results[target][kind]={'fold_macro_f1':scores[target],'mean_macro_f1':float(np.mean(scores[target])),
                                   'std_macro_f1':float(np.std(scores[target])),'fold_count':5}
    context['selection']={target:{'candidates':candidates,'selected':max(candidates,key=lambda c:candidates[c]['mean_macro_f1']),
                                   'selection_data':'train-only grouped CV; shared vectorizer fitted within each fold',
                                   'shared_fold_manifest':str(context['path']/'cv_folds.csv')}
                           for target,candidates in results.items()}
    write_json(context['path']/'head_selection.json',context['selection'])
    print(json.dumps(context['selection'],indent=2),flush=True)
    return context['selection']


def prepare_head_runs(context: dict) -> dict:
    runs={}
    for target in TARGETS:
        run=open_run(context['root'],'message',target=target)
        run['selection']=context['selection'][target]
        run['code_snapshot']['message_heads.py']=file_digest(Path(__file__))
        config=json.loads((run['path']/'run_config.json').read_text(encoding='utf-8'))
        config['code_snapshot']=run['code_snapshot']
        config['shared_cv_folds']=str(context['path']/'cv_folds.csv')
        write_json(run['path']/'run_config.json',config)
        write_json(run['path']/'selection.json',run['selection'])
        runs[target]=run
    return runs
