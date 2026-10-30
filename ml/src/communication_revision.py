"""One fixed word-model revision for each existing email/transcript task."""
from pathlib import Path
from datetime import datetime,timezone
import copy,json,time
import pandas as pd
import numpy as np
import joblib
from sklearn.pipeline import Pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.metrics import f1_score
from threadpoolctl import threadpool_limits
from .message_revision import NormalizeMessage,indic_tokens
from .data_audit import file_digest,digest,normalized_text,assert_group_disjoint
from .training import open_run,write_json,metrics,InferencePipeline,finalize_bundle


def prepare_communications(root,message_pointer):
    root=Path(root)
    assert file_digest(Path(message_pointer['manifest']))==message_pointer['manifest_sha256']
    manifest=json.loads(Path(message_pointer['manifest']).read_text(encoding='utf-8'))
    message=pd.read_parquet(manifest['payloads']['message']['path'])
    synthetic=message[message.origin.eq('synthetic_contrast_v1')].copy()
    version='communication_contrast_'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    folder=root/'processed'/version;folder.mkdir()
    splits=root/'splits'/version;splits.mkdir()
    audit={}
    for task in ('transcript','email'):
        original=manifest['payloads'][task]
        assert file_digest(Path(original['path']))==original['sha256']
        base=pd.read_parquet(original['path'])
        extra=synthetic.copy()
        if task=='transcript':
            extra=extra[extra.label.isin(['benign','scam'])].copy()
            extra['text']='Caller: '+extra.text+'\nRecipient: I am listening.'
        else:
            extra['label']=extra.label.map({'benign':'ham','spam':'unwanted','scam':'unwanted'})
            extra['text']='Subject: Notice\n\n'+extra.text+'\n\nMessage sent for your attention.'
        extra['task']=task
        extra['record_id']=extra.record_id.map(lambda value:digest(task+':contrast-v1:'+value))
        extra['exact_hash']=extra.text.map(lambda text:digest(normalized_text(text)))
        frame=pd.concat([base,extra],ignore_index=True)
        assert frame.record_id.is_unique;assert_group_disjoint(frame)
        path=folder/(task+'.parquet');frame.to_parquet(path,index=False)
        split=splits/(task+'_splits.csv')
        frame[['record_id','group_id','partition','source','language','label','origin']].to_csv(split,index=False)
        manifest['payloads'][task]={'path':str(path),'sha256':file_digest(path),'split_path':str(split),'split_sha256':file_digest(split)}
        manifest['task_summaries'][task]={'rows':len(frame),'groups':int(frame.group_id.nunique()),
            'partitions':{str(p):g.label.value_counts().to_dict() for p,g in frame.groupby('partition')},'sources':frame.source.value_counts().to_dict()}
        manifest.setdefault('partition_exposure',{})[task]={
            'test':'Original task test is previously observed diagnostic evidence; added loan-family AI-authored stress rows are not independent real-world validation.',
            'external':'Existing source holdout already observed; not a new untouched test. No new authentic media benchmark.'}
        audit[task]={'base_rows_unchanged':len(base),'synthetic_rows':len(extra),'families':int(extra.group_id.nunique()),
            'training_weight':5 if task=='transcript' else 20,'labels':sorted(frame.label.unique()),
            'transformation':'Fixed caller/recipient framing, excluding advertisements' if task=='transcript' else 'Fixed neutral subject/body framing; ham versus unwanted, not pure phishing labels'}
    manifest.update(version=version,created_at_utc=datetime.now(timezone.utc).isoformat(),parent_manifest=message_pointer,communication_revision=audit)
    path=folder/'audit_manifest.json';write_json(path,manifest)
    pointer={'version':version,'manifest':str(path),'manifest_sha256':file_digest(path)}
    write_json(folder/'revision_pointer.json',pointer)
    print(json.dumps({'revision':pointer,'audit':audit},indent=2),flush=True)
    return pointer


def word_pipeline():
    return Pipeline([('normalize',NormalizeMessage()),('tfidf',TfidfVectorizer(tokenizer=indic_tokens,token_pattern=None,
        lowercase=False,ngram_range=(1,2),max_features=30000,min_df=2,max_df=.995,sublinear_tf=True,dtype=np.float32)),
        ('classifier',LogisticRegression(C=2.,class_weight='balanced',max_iter=300,tol=1e-3,random_state=42))])


def open_communication_run(root,task,pointer):
    if task not in ('email','transcript'): raise ValueError('Unsupported communication task')
    run=open_run(root,task)
    assert file_digest(Path(pointer['manifest']))==pointer['manifest_sha256']
    manifest=json.loads(Path(pointer['manifest']).read_text(encoding='utf-8'))
    entry=manifest['payloads'][task];assert file_digest(Path(entry['path']))==entry['sha256']
    frame=pd.read_parquet(entry['path']);assert_group_disjoint(frame);frame['target']=frame.label.astype(str)
    run.update(data=frame,pointer=pointer,manifest=manifest,partition_exposure=manifest['partition_exposure'][task])
    for name in ('message_revision.py','communication_revision.py'):
        run['code_snapshot'][name]=file_digest(Path(__file__).with_name(name))
    config=json.loads((run['path']/'run_config.json').read_text(encoding='utf-8'))
    config.update(dataset_version=manifest['version'],dataset_manifest_sha256=pointer['manifest_sha256'],
        code_snapshot=run['code_snapshot'],partition_exposure=run['partition_exposure'],
        selection='Single predeclared word C2 recipe; five grouped folds; validation threshold only. No external search.',
        synthetic_weight=5 if task=='transcript' else 20,
        development_gates={'natural_macro_f1_min':.9 if task=='transcript' else .92,'synthetic_macro_f1_min':.8,'natural_benign_false_alarm_max':.1})
    write_json(run['path']/'run_config.json',config)
    print(json.dumps({'run_id':run['run_id'],'task':task,'config':config},indent=2),flush=True)
    return run


def weights(run,frame):
    return np.where(frame.origin.eq('synthetic_contrast_v1'),5. if run['task']=='transcript' else 20.,1.)


def communication_cv(run):
    train=run['data'][run['data'].partition.eq('train')].reset_index(drop=True)
    folds=list(StratifiedGroupKFold(n_splits=5,shuffle=True,random_state=42).split(train.text,train.target,train.group_id))
    scores=[];assignment=np.full(len(train),-1)
    for number,(fit,val) in enumerate(folds,1):
        assert not set(train.iloc[fit].group_id)&set(train.iloc[val].group_id)
        model=word_pipeline();started=time.perf_counter()
        with threadpool_limits(limits=4):
            model.fit(train.iloc[fit].text.tolist(),train.iloc[fit].target.to_numpy(),classifier__sample_weight=weights(run,train.iloc[fit]))
            predicted=model.predict(train.iloc[val].text.tolist())
        scores.append(float(f1_score(train.iloc[val].target,predicted,average='macro')));assignment[val]=number-1
        print(f"{run['task']} revision fold {number}/5 macro-F1={scores[-1]:.6f}, seconds={time.perf_counter()-started:.1f}",flush=True)
        write_json(run['path']/'revision_cv_progress.json',{'scores':scores,'completed_folds':len(scores),'total_folds':5})
    pd.DataFrame({'record_id':train.record_id,'group_id':train.group_id,'fold':assignment}).to_csv(run['path']/'cv_folds.csv',index=False)
    run['selection']={'selected':'unicode_contrast_word','selection_data':'Fixed predeclared recipe; train-only grouped CV',
        'candidates':{'unicode_contrast_word':{'fold_macro_f1':scores,'mean_macro_f1':float(np.mean(scores)),'fold_count':5}}}
    write_json(run['path']/'selection.json',run['selection']);return run['selection']


def communication_fit(run):
    data=run['data'];train=data[data.partition.eq('train')];val=data[data.partition.eq('val')]
    model=word_pipeline();started=time.perf_counter()
    with threadpool_limits(limits=4):
        model.fit(train.text.tolist(),train.target.to_numpy(),classifier__sample_weight=weights(run,train))
        p=model.predict_proba(val.text.tolist())
    natural=~val.origin.eq('synthetic_contrast_v1').to_numpy();negative='ham' if run['task']=='email' else 'benign'
    benign=natural&val.target.eq(negative).to_numpy();column=list(model.classes_).index(run['positive'])
    choices=[]
    for value in np.linspace(.05,.95,19):
        pred=np.where(p[:,column]>=value,run['positive'],negative)
        fpr=float(np.mean(pred[benign]!=negative))
        if fpr<=.1: choices.append((float(f1_score(val.target,pred,average='macro')),-abs(float(value)-.5),float(value)))
    threshold=max(choices)[2] if choices else .5
    wrapped=InferencePipeline(model,threshold,run['positive'],run['run_id'])
    pred=np.where(p[:,column]>=threshold,run['positive'],negative)
    report=metrics(val.target.to_numpy(),pred,p,model.classes_,run['positive'])
    report['natural_validation']=metrics(val.target.to_numpy()[natural],pred[natural],p[natural],model.classes_,run['positive'])
    report['synthetic_validation']=metrics(val.target.to_numpy()[~natural],pred[~natural],p[~natural],model.classes_,run['positive'])
    report.update(threshold=threshold,fit_seconds=time.perf_counter()-started,untrained_labels=[],
        natural_benign_false_alarm=float(np.mean(pred[benign]!=negative)),threshold_selection='Fixed validation grid, natural benign FPR <=10%, overall validation macro-F1; no final-test tuning.')
    report['development_gates_passed']=bool(choices) and report['natural_validation']['macro_f1']>=(.9 if run['task']=='transcript' else .92) and report['synthetic_validation']['macro_f1']>=.8 and report['natural_benign_false_alarm']<=.1
    run['model']=wrapped;run['validation']=report
    write_json(run['path']/'validation_metrics.json',report);joblib.dump(wrapped,run['path']/'development_pipeline.joblib',compress=3)
    print(json.dumps({key:report[key] for key in ('macro_f1','natural_benign_false_alarm','development_gates_passed','fit_seconds','threshold')},indent=2),flush=True)
    print('Natural macro-F1:',report['natural_validation']['macro_f1'],'Synthetic macro-F1:',report['synthetic_validation']['macro_f1'],flush=True)
    return report


def communication_finalize(run):
    if not run['validation']['development_gates_passed']: raise ValueError('Development gates failed; final scoring blocked')
    result=finalize_bundle(run)
    write_json(run['root']/'trained_models/quality_reviews'/(run['run_id']+'.json'),{
        'run_id':run['run_id'],'deployment_eligible':True,'decision':'research_candidate_pending_explicit_selection',
        'production_quality_claim':False,'limits':'Synthetic augmentation and previously observed source tests; no new authentic audio or independent natural Gujarati evidence. No automatic registry promotion.'})
    return result
