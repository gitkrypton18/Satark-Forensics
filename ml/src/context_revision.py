"""Contextual communication revision with fixed gates and preserved provenance."""
from pathlib import Path
from datetime import datetime,timezone
import json,time
import numpy as np
import pandas as pd
import joblib
from sklearn.pipeline import Pipeline,FeatureUnion
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.metrics import f1_score
from threadpoolctl import threadpool_limits
from .message_revision import NormalizeMessage,indic_tokens
from .context_features import ContextSignals
from .data_audit import file_digest,assert_group_disjoint
from .training import open_run,write_json,metrics,InferencePipeline,finalize_bundle


def prepare_context(root,parent_pointer):
    root=Path(root)
    assert file_digest(Path(parent_pointer['manifest']))==parent_pointer['manifest_sha256']
    manifest=json.loads(Path(parent_pointer['manifest']).read_text(encoding='utf-8'))
    original=manifest['payloads']['message'];assert file_digest(Path(original['path']))==original['sha256']
    frame=pd.read_parquet(original['path']);text=frame.text
    protective=text.str.contains(r'(?i)do not share|never share|do not disclose',regex=True)
    secret=text.str.contains(r'(?i)otp|one.?time.password|\bpin\b|password',regex=True)
    link=text.str.contains(r'(?i)https?://|www\.|[a-z0-9-]+\.(?:com|in|co|net|org)\b',regex=True)
    request=text.str.contains(r'(?i)(?:send|tell|share|read|give|provide).{0,35}(?:me|us|caller)|(?:me|us).{0,35}(?:otp|password|\bpin\b)',regex=True)
    exclude=frame.partition.eq('train')&frame.label.ne('benign')&protective&secret&~link&~request
    version='context_communications_'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    folder=root/'processed'/version;folder.mkdir();splits=root/'splits'/version;splits.mkdir()
    review=frame[exclude].copy();review['review_reason']='Ambiguous non-benign label on protective-secret text without observed URL/direct request; excluded from training only, not relabelled benign.'
    review.to_csv(folder/'training_supervision_review.csv',index=False)
    frame=frame[~exclude].copy();assert_group_disjoint(frame)
    path=folder/'message.parquet';frame.to_parquet(path,index=False)
    split=splits/'message_splits.csv';frame[['record_id','group_id','partition','source','language','label','origin']].to_csv(split,index=False)
    manifest['payloads']['message']={'path':str(path),'sha256':file_digest(path),'split_path':str(split),'split_sha256':file_digest(split)}
    manifest['task_summaries']['message']={'rows':len(frame),'groups':int(frame.group_id.nunique()),
        'partitions':{str(p):g.label.value_counts().to_dict() for p,g in frame.groupby('partition')},'sources':frame.source.value_counts().to_dict()}
    source=root/'datasets/messages/mendeley_smishing_original/extracted/Dataset_5971.csv'
    seed=Path(frame.loc[frame.origin.eq('synthetic_contrast_v1'),'source_file'].iloc[0])
    for source_path,parsed in ((source,5971),(seed,27)):
        relative=source_path.relative_to(root).as_posix()
        if not any(s['path']==relative for s in manifest['source_reports']):
            manifest['source_reports'].append({'path':relative,'bytes':source_path.stat().st_size,'sha256':file_digest(source_path),
                'parsed':parsed,'accepted':parsed,'rejected':0,'notes':'Original-author or AI-authored development source; use/split/overlap limits recorded separately.'})
    manifest.update(version=version,created_at_utc=datetime.now(timezone.utc).isoformat(),parent_manifest=parent_pointer,
        context_revision={'training_review_exclusions':len(review),'review_path':str(folder/'training_supervision_review.csv'),
            'automatic_relabels':0,'validation_test_rows_unchanged':True,
            'features':'Existing TF-IDF plus fixed numeric context observations, learned weights; no rule directly assigns a verdict.',
            'synthetic_data_limits':'Grouped AI-authored development augmentation, not independent Gujarati/media validation.'})
    target=folder/'audit_manifest.json';write_json(target,manifest)
    pointer={'version':version,'manifest':str(target),'manifest_sha256':file_digest(target)}
    write_json(folder/'revision_pointer.json',pointer)
    print(json.dumps({'revision':pointer,'training_review_exclusions':len(review),'raw_sources_deleted':0,'labels_automatically_changed':0},indent=2),flush=True)
    return pointer


def context_pipeline(task):
    word=TfidfVectorizer(tokenizer=indic_tokens,token_pattern=None,lowercase=False,ngram_range=(1,2),
        max_features=40000 if task=='message' else 30000,min_df=2,max_df=.995,sublinear_tf=True,dtype=np.float32)
    components=[('word',word)]
    if task=='message':
        components.append(('char',TfidfVectorizer(analyzer='char',lowercase=False,ngram_range=(3,5),max_features=50000,min_df=3,max_df=.995,sublinear_tf=True,dtype=np.float32)))
    components.append(('context',Pipeline([('observe',ContextSignals()),('vectorize',DictVectorizer(sparse=True,dtype=np.float32))])))
    return Pipeline([('normalize',NormalizeMessage()),('features',FeatureUnion(components,transformer_weights={'context':2.})),
        ('classifier',LogisticRegression(C=2.,class_weight='balanced',max_iter=300,tol=1e-3,random_state=42))])


def open_context_run(root,task,pointer):
    if task not in ('message','email','transcript'): raise ValueError('Unsupported communication task')
    run=open_run(root,task)
    assert file_digest(Path(pointer['manifest']))==pointer['manifest_sha256']
    manifest=json.loads(Path(pointer['manifest']).read_text(encoding='utf-8'))
    entry=manifest['payloads'][task];assert file_digest(Path(entry['path']))==entry['sha256']
    frame=pd.read_parquet(entry['path']);assert_group_disjoint(frame);frame['target']=frame.label.astype(str)
    run.update(data=frame,pointer=pointer,manifest=manifest,partition_exposure=manifest['partition_exposure'][task])
    for name in ('message_revision.py','context_features.py','context_revision.py'):
        run['code_snapshot'][name]=file_digest(Path(__file__).with_name(name))
    run['synthetic_weight']=20. if task=='email' else 5.
    config=json.loads((run['path']/'run_config.json').read_text(encoding='utf-8'))
    config.update(dataset_version=manifest['version'],dataset_manifest_sha256=pointer['manifest_sha256'],code_snapshot=run['code_snapshot'],
        partition_exposure=run['partition_exposure'],synthetic_weight=run['synthetic_weight'],
        selection='One contextual C2 balanced recipe; grouped training CV; fixed context weight 2; validation-only threshold.',
        development_gates={'natural_macro_f1_min':.94 if task=='message' else .92 if task=='email' else .9,
            'synthetic_macro_f1_min':.8,'natural_benign_false_alarm_max':.05 if task=='message' else .1},
        message_reserved_author_gates={'macro_f1_min':.8,'benign_false_alarm_max':.1},
        other_holdout_policy='Previously observed diagnostic source: no more than 0.02 macro-F1/FPR deterioration; transcript remains provisional due tiny source.')
    write_json(run['path']/'run_config.json',config)
    print(json.dumps({'run_id':run['run_id'],'task':task,'synthetic_weight':run['synthetic_weight'],'config_path':str(run['path']/'run_config.json')},indent=2),flush=True)
    return run


def weights(run,frame): return np.where(frame.origin.eq('synthetic_contrast_v1'),run['synthetic_weight'],1.)


def context_cv(run):
    train=run['data'][run['data'].partition.eq('train')].reset_index(drop=True)
    folds=list(StratifiedGroupKFold(n_splits=5,shuffle=True,random_state=42).split(train.text,train.target,train.group_id))
    scores=[];assignment=np.full(len(train),-1)
    for number,(fit,val) in enumerate(folds,1):
        assert not set(train.iloc[fit].group_id)&set(train.iloc[val].group_id)
        model=context_pipeline(run['task']);started=time.perf_counter()
        with threadpool_limits(limits=4):
            model.fit(train.iloc[fit].text.tolist(),train.iloc[fit].target.to_numpy(),classifier__sample_weight=weights(run,train.iloc[fit]))
            pred=model.predict(train.iloc[val].text.tolist())
        scores.append(float(f1_score(train.iloc[val].target,pred,average='macro')));assignment[val]=number-1
        print(f"{run['task']} contextual fold {number}/5 macro-F1={scores[-1]:.6f}, seconds={time.perf_counter()-started:.1f}",flush=True)
        write_json(run['path']/'context_cv_progress.json',{'scores':scores,'completed_folds':len(scores),'total_folds':5})
    pd.DataFrame({'record_id':train.record_id,'group_id':train.group_id,'fold':assignment}).to_csv(run['path']/'cv_folds.csv',index=False)
    run['selection']={'selected':'contextual_word_char' if run['task']=='message' else 'contextual_word',
        'selection_data':'Single recipe, five grouped training folds; no final outcome search',
        'candidates':{'contextual':{'fold_macro_f1':scores,'mean_macro_f1':float(np.mean(scores)),'fold_count':5}}}
    write_json(run['path']/'selection.json',run['selection']);return run['selection']


def context_fit(run):
    data=run['data'];train=data[data.partition.eq('train')];val=data[data.partition.eq('val')]
    model=context_pipeline(run['task']);started=time.perf_counter()
    with threadpool_limits(limits=4):
        model.fit(train.text.tolist(),train.target.to_numpy(),classifier__sample_weight=weights(run,train))
        p=model.predict_proba(val.text.tolist())
    natural=~val.origin.eq('synthetic_contrast_v1').to_numpy()
    negative='ham' if run['task']=='email' else 'benign';benign=natural&val.target.eq(negative).to_numpy()
    threshold=.5;choices=[]
    if len(model.classes_)==2:
        column=list(model.classes_).index(run['positive'])
        for value in np.linspace(.05,.95,19):
            pred=np.where(p[:,column]>=value,run['positive'],negative)
            if float(np.mean(pred[benign]!=negative))<=.1:
                choices.append((float(f1_score(val.target,pred,average='macro')),-abs(float(value)-.5),float(value)))
        if choices: threshold=max(choices)[2]
        pred=np.where(p[:,column]>=threshold,run['positive'],negative)
    else: pred=model.classes_[p.argmax(axis=1)]
    wrapped=InferencePipeline(model,threshold,run['positive'],run['run_id'])
    report=metrics(val.target.to_numpy(),pred,p,model.classes_,run['positive'])
    report['natural_validation']=metrics(val.target.to_numpy()[natural],pred[natural],p[natural],model.classes_,run['positive'])
    report['synthetic_validation']=metrics(val.target.to_numpy()[~natural],pred[~natural],p[~natural],model.classes_,run['positive'])
    report.update(threshold=threshold,fit_seconds=time.perf_counter()-started,untrained_labels=[],
        natural_benign_false_alarm=float(np.mean(pred[benign]!=negative)),threshold_selection='Multiclass argmax, or fixed validation-only threshold grid with natural benign FPR <=10%; no test tuning.')
    minimum=.94 if run['task']=='message' else .92 if run['task']=='email' else .9
    limit=.05 if run['task']=='message' else .1
    report['development_gates_passed']=report['natural_validation']['macro_f1']>=minimum and report['synthetic_validation']['macro_f1']>=.8 and report['natural_benign_false_alarm']<=limit and (len(model.classes_)==3 or bool(choices))
    run['model']=wrapped;run['validation']=report
    write_json(run['path']/'validation_metrics.json',report);joblib.dump(wrapped,run['path']/'development_pipeline.joblib',compress=3)
    print(json.dumps({'natural_macro_f1':report['natural_validation']['macro_f1'],'synthetic_macro_f1':report['synthetic_validation']['macro_f1'],
        'natural_benign_false_alarm':report['natural_benign_false_alarm'],'development_gates_passed':report['development_gates_passed'],'threshold':threshold,'seconds':report['fit_seconds']},indent=2),flush=True)
    return report


def context_finalize(run):
    if not run['validation']['development_gates_passed']: raise ValueError('Development gates failed; reserved outcomes remain unscored')
    result=finalize_bundle(run)
    report=json.loads((Path(result['bundle'])/'metrics.json').read_text(encoding='utf-8'))
    eligible=True
    if run['task']=='message':
        external=report['final_holdouts']['external']
        confusion=np.asarray(external['confusion_matrix']);negative=external['class_order'].index('benign')
        fpr=1-float(confusion[negative,negative]/confusion[negative].sum())
        eligible=external['macro_f1']>=.8 and fpr<=.1
    else:
        registry=json.loads((run['root']/'trained_models/deployment_selection.json').read_text(encoding='utf-8'))
        old=json.loads((Path(registry['classifiers'][run['task']]['bundle'])/'metrics.json').read_text(encoding='utf-8'))
        for partition in ('test','external'):
            before=old['final_holdouts'][partition];after=report['final_holdouts'][partition]
            if not before.get('records'): continue
            # Added AI-authored test rows are reported separately in slices, so compare natural slice only.
            actual=after['slices']['origin'].get('unknown')
            macro=actual['macro_f1'] if partition=='test' and actual else after['macro_f1']
            eligible &= macro>=before['macro_f1']-.02
            if partition=='external' and 'false_positive_rate' in before:
                eligible &= after['false_positive_rate']<=before['false_positive_rate']+.02
    review={'run_id':run['run_id'],'deployment_eligible':bool(eligible),
        'decision':'research_candidate_pending_explicit_selection' if eligible else 'rejected_after_frozen_diagnostic_evaluation',
        'production_quality_claim':False,'limits':'Grouped AI-authored augmentation is not independent language/media accuracy. Tests/legacy sources are observed, transcript support tiny, and source labels noisy. No automatic registry promotion.'}
    write_json(run['root']/'trained_models/quality_reviews'/(run['run_id']+'.json'),review)
    print(json.dumps(review,indent=2),flush=True)
    return result
