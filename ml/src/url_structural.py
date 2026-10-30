"""Scheme-neutral structural URL model with cached, unlearned numeric features."""
from pathlib import Path
from urllib.parse import urlsplit,urlunsplit
import json
import time
import joblib
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator,TransformerMixin
from sklearn.pipeline import Pipeline
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.metrics import f1_score
from threadpoolctl import threadpool_limits
from .data_audit import canonical_url,file_digest
from .features import URLFeatures
from .training import open_run,write_json,metrics,InferencePipeline

NUMERIC=('url_length','host_length','path_length','query_length','host_dots','host_hyphens',
 'host_digit_ratio','url_digit_ratio','special_ratio','path_depth','query_parameters','percent_count','at_count',
 'equal_count','question_count','slash_count','host_entropy','url_entropy','longest_host_label','is_ip',
 'has_port','has_userinfo','punycode','nested_http')+tuple('token_'+w for w in ('login','verify','account','secure','update','payment','bank','password'))
TLDS=('com','org','net','edu','gov','in','uk','co','io','info','biz','xyz','top','online','site','shop','ru','cn','de','fr','au','ca','br','it','nl','jp','us','app','tech','live','me','tk')


def neutral(value):
    if not isinstance(value,str): raise ValueError('Expected URL string')
    p=urlsplit(canonical_url(value)); host=p.hostname or ''
    host='['+host+']' if ':' in host else host
    if p.port and p.port not in (80,443): host+=':'+str(p.port)
    credentials=p.netloc.rsplit('@',1)[0]+'@' if '@' in p.netloc else ''
    return urlunsplit(('http',credentials+host,p.path,p.query,''))


class URLStructuralFeatures(BaseEstimator,TransformerMixin):
    def fit(self,X,y=None): return self
    def get_feature_names_out(self,input_features=None):
        return np.array(NUMERIC+tuple('tld_'+t for t in TLDS)+('tld_length',),dtype=object)
    def transform(self,X):
        values=list(X); result=np.empty((len(values),len(self.get_feature_names_out())),dtype=np.float32)
        extractor=URLFeatures()
        for start in range(0,len(values),4096):
            rows=extractor.transform([neutral(v) for v in values[start:start+4096]])
            for i,row in enumerate(rows,start):
                result[i]=[float(row[k]) for k in NUMERIC]+[float(row['tld']==t) for t in TLDS]+[len(row['tld'])]
        if not np.isfinite(result).all(): raise ValueError('Nonfinite URL features')
        return result


def classifier():
    return HistGradientBoostingClassifier(max_iter=220,max_leaf_nodes=31,max_bins=128,min_samples_leaf=30,
        learning_rate=0.1,l2_regularization=2.0,class_weight='balanced',early_stopping=False,random_state=42)


def open_structural_run(root):
    run=open_run(root,'url')
    for name in ('url_structural.py','url_robust_training.py','url_scheme.py'):
        run['code_snapshot'][name]=file_digest(Path(__file__).parent/name)
    path=run['path']/'run_config.json'; config=json.loads(path.read_text(encoding='utf-8'))
    config.update(code_snapshot=run['code_snapshot'],recipe='scheme_neutral_numeric_hgb_220_fixed',
        selection='Fixed structural recipe after rejecting character-only model on development data. No external benchmark scoring yet.',
        features=URLStructuralFeatures().get_feature_names_out().tolist(),
        feature_cache='Pure unlearned feature extraction on training rows only; no labels/source metadata/domain lookup; no learned vectorizer or global statistics.',
        threshold_policy='Fixed 0.05..0.95 grid, validation macro-F1 subject to benign FPR <=0.02.',
        quality_policy={'external_macro_f1_min':0.85,'external_false_positive_rate_max':0.10,'protocol_flip_fraction_max':0.0,'production_quality_claim':False})
    write_json(path,config); print(json.dumps(config,indent=2),flush=True)
    return run


def structural_cv(run):
    train=run['data'][run['data'].partition=='train'].reset_index(drop=True)
    transformer=URLStructuralFeatures(); started=time.perf_counter()
    X=transformer.transform(train.text.tolist())
    print(f'Extracted unlearned structural features {X.shape}, seconds={time.perf_counter()-started:.1f}',flush=True)
    cache=run['path']/'train_structural_features.npy'; np.save(cache,X,allow_pickle=False)
    write_json(run['path']/'feature_cache.json',{'sha256':file_digest(cache),'shape':list(X.shape),'learned_on_any_data':False,
        'source_payload_sha256':run['manifest']['payloads']['url']['sha256'],'record_order':'training partition row order in immutable payload'})
    scores=[]; assignments=np.full(len(train),-1,dtype=int)
    for fold,(fit,val) in enumerate(StratifiedGroupKFold(n_splits=5,shuffle=True,random_state=42).split(train.text,train.target,train.group_id)):
        assert not set(train.iloc[fit].group_id)&set(train.iloc[val].group_id)
        assignments[val]=fold; model=classifier(); started=time.perf_counter()
        with threadpool_limits(limits=4):
            model.fit(X[fit],train.iloc[fit].target.to_numpy()); prediction=model.predict(X[val])
        scores.append(float(f1_score(train.iloc[val].target,prediction,average='macro')))
        print(f'Structural fold {fold+1}/5 macro-F1={scores[-1]:.6f}, seconds={time.perf_counter()-started:.1f}',flush=True)
        write_json(run['path']/'structural_cv_progress.json',{'scores':scores,'completed_folds':len(scores),'total_folds':5})
    pd.DataFrame({'record_id':train.record_id,'group_id':train.group_id,'fold':assignments}).to_csv(run['path']/'cv_folds.csv',index=False)
    selection={'selected':'scheme_neutral_structural_hgb','selection_data':'Fixed recipe, grouped training CV only',
        'candidates':{'scheme_neutral_structural_hgb':{'fold_macro_f1':scores,'mean_macro_f1':float(np.mean(scores)),
            'std_macro_f1':float(np.std(scores)),'fold_count':5}}}
    run['selection']=selection; write_json(run['path']/'selection.json',selection)
    print(json.dumps(selection,indent=2),flush=True); return selection


def structural_fit_validation(run):
    train=run['data'][run['data'].partition=='train']; val=run['data'][run['data'].partition=='val']
    cache=run['path']/'train_structural_features.npy'
    info=json.loads((run['path']/'feature_cache.json').read_text(encoding='utf-8'))
    assert file_digest(cache)==info['sha256'] and info['source_payload_sha256']==run['manifest']['payloads']['url']['sha256']
    X=np.load(cache,allow_pickle=False); assert len(X)==len(train)
    transformer=URLStructuralFeatures(); started=time.perf_counter(); model=classifier()
    with threadpool_limits(limits=4):
        model.fit(X,train.target.to_numpy()); V=transformer.transform(val.text.tolist()); p=model.predict_proba(V)
    col=list(model.classes_).index('phishing'); negatives=val.target.to_numpy()=='benign'; options=[]
    for threshold in np.linspace(0.05,0.95,19):
        guessed=np.where(p[:,col]>=threshold,'phishing','benign')
        if float(np.mean(guessed[negatives]=='phishing'))<=0.02:
            options.append((float(f1_score(val.target,guessed,average='macro')),-abs(threshold-0.5),float(threshold)))
    if not options: raise ValueError('No threshold satisfies validation false-positive gate')
    threshold=max(options)[2]; pipeline=Pipeline([('features',transformer),('classifier',model)])
    wrapped=InferencePipeline(pipeline,threshold,'phishing',run['run_id'])
    guessed=wrapped.predict(val.text.tolist())
    result=metrics(val.target.to_numpy(),guessed,p,model.classes_,'phishing')
    result.update(threshold=threshold,untrained_labels=[],fit_seconds=time.perf_counter()-started,
        threshold_selection='Validation macro-F1 on fixed grid with benign FPR <=2%; no external tuning.')
    run['model']=wrapped; run['validation']=result
    joblib.dump(wrapped,run['path']/'development_pipeline.joblib',compress=3)
    write_json(run['path']/'validation_metrics.json',result)
    print(json.dumps(result,indent=2),flush=True); return result
