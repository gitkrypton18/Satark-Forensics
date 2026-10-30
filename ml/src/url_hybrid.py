"""Domain-diverse character/word/structural URL classifier, selected on development only."""
from pathlib import Path
import json
import time
import joblib
import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.base import BaseEstimator,ClassifierMixin
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import FeatureUnion
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.metrics import f1_score
from threadpoolctl import threadpool_limits
from .training import open_run,write_json,metrics,InferencePipeline
from .data_audit import file_digest
from .url_structural import URLStructuralFeatures,neutral


class URLHybrid(ClassifierMixin,BaseEstimator):
    def __init__(self,C=2.0): self.C=C
    @property
    def classes_(self): return self.classifier_.classes_
    def fit(self,X,y,*,numeric_features=None):
        values=[neutral(v) for v in X]
        self.vectorizer_=FeatureUnion([
            ('char',TfidfVectorizer(analyzer='char',ngram_range=(3,5),max_features=60000,min_df=2,max_df=.995,sublinear_tf=True,dtype=np.float32)),
            ('word',TfidfVectorizer(token_pattern=r'(?u)\b[a-zA-Z]{2,}\b',ngram_range=(1,1),max_features=20000,min_df=2,max_df=.995,sublinear_tf=True,dtype=np.float32))])
        text=self.vectorizer_.fit_transform(values)
        numeric=URLStructuralFeatures().transform(values) if numeric_features is None else np.asarray(numeric_features)
        assert len(numeric)==len(values) and np.isfinite(numeric).all()
        self.scaler_=StandardScaler(with_mean=False)
        features=sparse.hstack([text,sparse.csr_matrix(self.scaler_.fit_transform(numeric))],format='csr')
        self.classifier_=LogisticRegression(C=self.C,solver='liblinear',class_weight='balanced',max_iter=300,tol=1e-3,random_state=42)
        self.classifier_.fit(features,y)
        return self
    def predict_proba(self,X,*,numeric_features=None):
        values=[neutral(v) for v in X]
        text=self.vectorizer_.transform(values)
        numeric=URLStructuralFeatures().transform(values) if numeric_features is None else np.asarray(numeric_features)
        if len(numeric)!=len(values) or not np.isfinite(numeric).all(): raise ValueError('Invalid numeric feature cache')
        features=sparse.hstack([text,sparse.csr_matrix(self.scaler_.transform(numeric))],format='csr')
        return self.classifier_.predict_proba(features)
    def predict(self,X): return self.classes_[self.predict_proba(X).argmax(1)]


def open_hybrid(root):
    run=open_run(root,'url')
    for name in ('url_hybrid.py','url_structural.py','url_robust_training.py','url_scheme.py'):
        run['code_snapshot'][name]=file_digest(Path(__file__).parent/name)
    cache=run['root']/'experiments/url_20261030T173615999952Z/train_structural_features.npy'
    info=json.loads((cache.parent/'feature_cache.json').read_text(encoding='utf-8'))
    assert file_digest(cache)==info['sha256'] and info['source_payload_sha256']==run['manifest']['payloads']['url']['sha256']
    run['numeric_cache']=str(cache)
    path=run['path']/'run_config.json'; config=json.loads(path.read_text(encoding='utf-8'))
    config.update(code_snapshot=run['code_snapshot'],recipe='domain_cap5_char_word_structural_logistic_C2',
        selection='Fixed feature recipe; grouped five-fold CV. Final operating threshold on validation only, triage FPR <=10%. No external evaluation used.',
        domain_sampling='Within each CV fit or final training partition: sort record_id then keep at most five per (domain group,label); full validation/test retained. Original inputs are not deleted.',
        reason='Training domain counts range up to 26307; repeated-domain paths can dominate the vocabulary and fitted loss.',
        numeric_cache={'path':str(cache),'sha256':info['sha256'],'unlearned':True},
        external_gates={'macro_f1_min':.85,'false_positive_rate_max':.10,'protocol_flip_fraction_max':0.0},
        scope='Research review assistance, not automatic blocking or production accuracy.')
    write_json(path,config); print(json.dumps({'run_id':run['run_id'],'recipe':config['recipe'],'domain_sampling':config['domain_sampling']},indent=2),flush=True)
    return run


def capped_indices(frame):
    return frame.sort_values('record_id').groupby(['group_id','target'],sort=False).head(5).index.to_numpy()


def hybrid_cv(run):
    train=run['data'][run['data'].partition=='train'].reset_index(drop=True)
    numeric=np.load(run['numeric_cache'],allow_pickle=False,mmap_mode='r'); assert len(numeric)==len(train)
    scores=[]; assignments=np.full(len(train),-1,dtype=int); fit_counts=[]
    for fold,(fit,val) in enumerate(StratifiedGroupKFold(n_splits=5,shuffle=True,random_state=42).split(train.text,train.target,train.group_id)):
        assert not set(train.iloc[fit].group_id)&set(train.iloc[val].group_id)
        assignments[val]=fold; subset=capped_indices(train.iloc[fit]); model=URLHybrid(); started=time.perf_counter()
        with threadpool_limits(limits=4):
            model.fit(train.loc[subset].text.tolist(),train.loc[subset].target.to_numpy(),numeric_features=numeric[subset])
            p=model.predict_proba(train.iloc[val].text.tolist(),numeric_features=numeric[val])
        prediction=model.classes_[p.argmax(1)]
        scores.append(float(f1_score(train.iloc[val].target,prediction,average='macro'))); fit_counts.append(len(subset))
        print(f'Hybrid grouped fold {fold+1}/5: macro-F1={scores[-1]:.6f}, fit_rows={len(subset)}, seconds={time.perf_counter()-started:.1f}',flush=True)
        write_json(run['path']/'hybrid_cv_progress.json',{'scores':scores,'fit_rows':fit_counts,'completed_folds':len(scores),'total_folds':5})
        del model
    pd.DataFrame({'record_id':train.record_id,'group_id':train.group_id,'fold':assignments}).to_csv(run['path']/'cv_folds.csv',index=False)
    result={'selected':'domain_diverse_hybrid','selection_data':'Fixed recipe; train-only grouped CV with within-fit domain cap',
        'candidates':{'domain_diverse_hybrid':{'fold_macro_f1':scores,'mean_macro_f1':float(np.mean(scores)),'std_macro_f1':float(np.std(scores)),'fold_count':5,'fit_rows':fit_counts}}}
    run['selection']=result; write_json(run['path']/'selection.json',result); print(json.dumps(result,indent=2),flush=True)
    return result


def hybrid_fit_validation(run):
    train=run['data'][run['data'].partition=='train'].reset_index(drop=True); val=run['data'][run['data'].partition=='val']
    subset=capped_indices(train); numeric=np.load(run['numeric_cache'],allow_pickle=False,mmap_mode='r')
    model=URLHybrid(); started=time.perf_counter()
    with threadpool_limits(limits=4):
        model.fit(train.loc[subset].text.tolist(),train.loc[subset].target.to_numpy(),numeric_features=numeric[subset])
        p=model.predict_proba(val.text.tolist())
    positive=list(model.classes_).index('phishing'); actual=val.target.to_numpy(); negative=actual=='benign'; options=[]
    for threshold in np.linspace(.05,.95,19):
        guessed=np.where(p[:,positive]>=threshold,'phishing','benign'); fpr=float(np.mean(guessed[negative]=='phishing'))
        if fpr<=.10: options.append((float(f1_score(actual,guessed,average='macro')),-fpr,float(threshold)))
    if not options: raise ValueError('No validation operating point meets triage false-positive limit')
    threshold=max(options)[2]; wrapped=InferencePipeline(model,threshold,'phishing',run['run_id'])
    guessed=np.where(p[:,positive]>=threshold,'phishing','benign')
    result=metrics(actual,guessed,p,model.classes_,'phishing')
    result.update(threshold=threshold,fit_rows=len(subset),fit_seconds=time.perf_counter()-started,untrained_labels=[],
        threshold_selection='Fixed-grid validation macro-F1 with triage FPR <=10%; no external outcome selection.')
    run['model']=wrapped; run['validation']=result
    write_json(run['path']/'validation_metrics.json',result); joblib.dump(wrapped,run['path']/'development_pipeline.joblib',compress=3)
    print(json.dumps(result,indent=2),flush=True); return result
