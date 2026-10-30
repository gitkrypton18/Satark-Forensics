"""Predeclared scheme-neutral URL recipe, evaluated without benchmark tuning."""
from pathlib import Path
import json
import time
import joblib
import numpy as np
import pandas as pd
from sklearn.pipeline import Pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.metrics import f1_score
from threadpoolctl import threadpool_limits
from .url_scheme import SchemeNeutralURLs
from .data_audit import file_digest
from .training import open_run,write_json,metrics,InferencePipeline,finalize_bundle


def candidate():
    return Pipeline([('scheme_neutral',SchemeNeutralURLs()),
        ('tfidf',TfidfVectorizer(analyzer='char',ngram_range=(3,5),max_features=60000,
            min_df=2,max_df=0.995,sublinear_tf=True,dtype=np.float32)),
        ('classifier',LogisticRegression(C=2.0,solver='liblinear',class_weight='balanced',
            max_iter=300,tol=1e-3,random_state=42))])


def open_robust_run(root):
    run=open_run(root,'url')
    for name in ('url_scheme.py','url_robust_training.py'):
        run['code_snapshot'][name]=file_digest(Path(__file__).parent/name)
    path=run['path']/'run_config.json'
    config=json.loads(path.read_text(encoding='utf-8'))
    config.update(code_snapshot=run['code_snapshot'],recipe='scheme_neutral_char_tfidf_logistic_C2',
        selection='Single predeclared recipe; grouped CV reports stability, no final-test selection.',
        threshold_policy='Fixed 0.05..0.95 grid, maximize validation macro-F1 among thresholds with benign FPR <= 0.02; abstain from quality acceptance if no such threshold.',
        quality_policy={'external_macro_f1_min':0.85,'external_false_positive_rate_max':0.10,
                        'protocol_flip_fraction_max':0.0,'scope':'Research assistance only; not real-world deployment certification.'})
    write_json(path,config)
    print('Single scheme-neutral recipe and quality gates recorded before CV or external scoring',flush=True)
    return run


def grouped_cv(run):
    train=run['data'][run['data'].partition=='train'].copy().reset_index(drop=True)
    splitter=StratifiedGroupKFold(n_splits=5,shuffle=True,random_state=42)
    scores=[]; assignments=np.full(len(train),-1,dtype=int)
    for fold,(fit,val) in enumerate(splitter.split(train.text,train.target,train.group_id)):
        assert not set(train.iloc[fit].group_id)&set(train.iloc[val].group_id)
        assignments[val]=fold
        model=candidate(); started=time.perf_counter()
        with threadpool_limits(limits=4):
            model.fit(train.iloc[fit].text.tolist(),train.iloc[fit].target.to_numpy())
            prediction=model.predict(train.iloc[val].text.tolist())
        scores.append(float(f1_score(train.iloc[val].target,prediction,labels=['benign','phishing'],average='macro')))
        print(f'Scheme-neutral fold {fold+1}/5 macro-F1={scores[-1]:.6f}, seconds={time.perf_counter()-started:.1f}',flush=True)
        write_json(run['path']/'scheme_neutral_cv_progress.json',{'scores':scores,'completed_folds':len(scores),'total_folds':5})
        del model
    pd.DataFrame({'record_id':train.record_id,'group_id':train.group_id,'fold':assignments}).to_csv(run['path']/'cv_folds.csv',index=False)
    selection={'selected':'scheme_neutral_char','selection_data':'Predeclared single recipe, grouped train-only CV for stability',
        'candidates':{'scheme_neutral_char':{'fold_macro_f1':scores,'mean_macro_f1':float(np.mean(scores)),
            'std_macro_f1':float(np.std(scores)),'fold_count':5}}}
    run['selection']=selection; write_json(run['path']/'selection.json',selection)
    print(json.dumps(selection,indent=2),flush=True)
    return selection


def fit_validation(run):
    train=run['data'][run['data'].partition=='train']
    val=run['data'][run['data'].partition=='val']
    model=candidate(); started=time.perf_counter()
    with threadpool_limits(limits=4):
        model.fit(train.text.tolist(),train.target.to_numpy())
        probabilities=model.predict_proba(val.text.tolist())
    column=list(model.classes_).index('phishing')
    options=[]; negatives=val.target.to_numpy()=='benign'
    for threshold in np.linspace(0.05,0.95,19):
        predictions=np.where(probabilities[:,column]>=threshold,'phishing','benign')
        fpr=float(np.mean(predictions[negatives]=='phishing'))
        if fpr<=0.02:
            options.append((float(f1_score(val.target,predictions,average='macro')),-abs(threshold-0.5),float(threshold)))
    if not options: raise ValueError('No validation threshold satisfies the predeclared 2% false-positive gate')
    threshold=max(options)[2]
    wrapped=InferencePipeline(model,threshold,'phishing',run['run_id'])
    prediction=wrapped.predict(val.text.tolist())
    result=metrics(val.target.to_numpy(),prediction,probabilities,model.classes_,'phishing')
    result.update(threshold=threshold,untrained_labels=[],fit_seconds=time.perf_counter()-started,
        threshold_selection='Validation macro-F1 on fixed grid subject to benign FPR <= 0.02; no benchmark tuning.')
    run['model']=wrapped; run['validation']=result
    joblib.dump(wrapped,run['path']/'development_pipeline.joblib',compress=3)
    write_json(run['path']/'validation_metrics.json',result)
    errors=val.loc[prediction!=val.target.to_numpy(),['record_id','source','language','target']].copy()
    errors['predicted']=prediction[prediction!=val.target.to_numpy()]
    errors.to_csv(run['path']/'validation_errors_ids_only.csv',index=False)
    print(json.dumps(result,indent=2),flush=True)
    return result


def finalize_review(run,stress):
    summary=finalize_bundle(run)
    report=json.loads((Path(summary['bundle'])/'metrics.json').read_text(encoding='utf-8'))
    external=report['final_holdouts']['external']
    passed=(external['macro_f1']>=0.85 and external['false_positive_rate']<=0.10
            and stress['overall_flip_fraction']==0.0)
    review={'run_id':run['run_id'],'deployment_eligible':passed,
        'decision':'research_pipeline_eligible' if passed else 'rejected_for_deployment',
        'production_quality_claim':False,'external_macro_f1':external['macro_f1'],
        'external_false_positive_rate':external['false_positive_rate'],
        'validation_protocol_flip_fraction':stress['overall_flip_fraction'],
        'predeclared_gates':{'macro_f1_min':0.85,'false_positive_rate_max':0.10,'protocol_flip_fraction_max':0.0},
        'external_exposure':run['partition_exposure']['external'],
        'limitations':'Research/non-commercial benchmark, balanced domain-diverse sample, source-level performance already observed. Scores are uncalibrated. Independent recent Indian/Gujarati and live-web validation is still absent. Not a production-quality certification.'}
    folder=run['root']/'trained_models/quality_reviews'; folder.mkdir(parents=True,exist_ok=True)
    write_json(folder/(run['run_id']+'.json'),review)
    print(json.dumps(review,indent=2),flush=True)
    return review
