"""Matched development-only frozen-E5 versus TF-IDF probe; not a final test."""
from __future__ import annotations
import json
from datetime import datetime, timezone
from pathlib import Path
import time
import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from threadpoolctl import threadpool_limits
from .data_audit import file_digest
from .features import text_pipeline
from .training import metrics, write_json


def run_embedding_comparison(resource_root: str | Path, *, per_class_train: int=1000,
                             validation_size: int=1500, batch_size: int=16) -> dict:
    import torch
    from transformers import AutoModel, AutoTokenizer
    root=Path(resource_root)
    pointer=json.loads((root/'processed/LATEST.json').read_text(encoding='utf-8'))
    assert file_digest(Path(pointer['manifest']))==pointer['manifest_sha256']
    manifest=json.loads(Path(pointer['manifest']).read_text(encoding='utf-8'))
    source=Path(manifest['payloads']['message']['path'])
    assert file_digest(source)==manifest['payloads']['message']['sha256']
    data=pd.read_parquet(source)
    train=pd.concat([part.sample(n=min(per_class_train,len(part)),random_state=42)
                     for _,part in data[data.partition=='train'].groupby('label')],ignore_index=True)
    validation=data[data.partition=='val'].copy()
    if len(validation)>validation_size:
        indices,_=train_test_split(np.arange(len(validation)),train_size=validation_size,
                                  stratify=validation.label.to_numpy(),random_state=42)
        validation=validation.iloc[indices].copy()
    assert not set(train.group_id)&set(validation.group_id)
    run_id='e5_development_probe_'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    output=root/'experiments'/run_id
    output.mkdir(parents=True,exist_ok=False)
    pd.concat([train.assign(probe_role='train'),validation.assign(probe_role='val')])[
        ['record_id','group_id','label','probe_role']].to_csv(output/'probe_samples.csv',index=False)
    y_train,y_val=train.label.to_numpy(),validation.label.to_numpy()
    word=text_pipeline('word_char')
    started=time.perf_counter()
    with threadpool_limits(limits=4):
        word.fit(train.text.tolist(),y_train)
        p=word.predict_proba(validation.text.tolist())
        word_result=metrics(y_val,word.predict(validation.text.tolist()),p,word.classes_)
    word_result['seconds']=time.perf_counter()-started
    model_path=root/'models/embeddings/multilingual-e5-small'
    tokenizer=AutoTokenizer.from_pretrained(str(model_path),local_files_only=True,trust_remote_code=False)
    encoder=AutoModel.from_pretrained(str(model_path),local_files_only=True,trust_remote_code=False).eval()
    torch.set_num_threads(4)
    texts=train.text.tolist()+validation.text.tolist()
    vectors=[]
    at_limit=0
    started=time.perf_counter()
    for start in range(0,len(texts),batch_size):
        batch=tokenizer(['query: '+text for text in texts[start:start+batch_size]],
                         padding=True,truncation=True,max_length=128,return_tensors='pt')
        at_limit+=int((batch['attention_mask'].sum(1)>=128).sum())
        with torch.inference_mode():
            hidden=encoder(**batch).last_hidden_state
            mask=batch['attention_mask'].unsqueeze(-1)
            pooled=(hidden*mask).sum(1)/mask.sum(1)
            vector=torch.nn.functional.normalize(pooled,p=2,dim=1).cpu().numpy()
        vectors.append(vector)
        if start and start%512==0:
            print(f'E5 encoded {min(start+batch_size,len(texts))}/{len(texts)} development records',flush=True)
    vectors=np.concatenate(vectors).astype(np.float32)
    assert vectors.shape==(len(texts),384) and np.isfinite(vectors).all()
    np.save(output/'frozen_embeddings.npy',vectors)
    classifier=LogisticRegression(C=2.0,class_weight='balanced',max_iter=300,tol=1e-3,random_state=42)
    with threadpool_limits(limits=4):
        classifier.fit(vectors[:len(train)],y_train)
        p=classifier.predict_proba(vectors[len(train):])
        e5_result=metrics(y_val,classifier.predict(vectors[len(train):]),p,classifier.classes_)
    e5_result['seconds_including_encoding']=time.perf_counter()-started
    joblib.dump(classifier,output/'probe_classifier_not_deployment.joblib',compress=3)
    result={'run_id':run_id,'dataset_manifest':pointer,'training_records':len(train),'validation_records':len(validation),
        'training_sampling':'up to 1000 per class; same samples for both candidates',
        'comparison_scope':'matched development subset, not final-test or full-training model selection',
        'tfidf_word_char':word_result,'frozen_e5':e5_result,'at_token_limit_records':at_limit,
        'encoder':{'weight_sha256':file_digest(model_path/'model.safetensors'),'local_files_only':True,
                   'prefix':'query: ','max_length':128,'pooling':'attention-mask mean','normalization':'L2','dimensions':384},
        'decision_note':'Use this as development evidence. A promising E5 probe needs full-data validation before replacing the selected full-data classifier. No final-test labels were read for this probe.',
        'artifact_path':str(output)}
    write_json(output/'comparison.json',result)
    print(json.dumps(result,indent=2),flush=True)
    return result
