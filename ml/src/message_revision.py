"""Bounded multilingual message redevelopment; observed diagnostics stay observed."""
from pathlib import Path
from datetime import datetime,timezone
import json,re,time,copy
import numpy as np
import pandas as pd
import joblib
from sklearn.base import BaseEstimator,TransformerMixin
from sklearn.pipeline import Pipeline,FeatureUnion
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.metrics import f1_score
from threadpoolctl import threadpool_limits
from .data_audit import normalized_text,template_text,digest,file_digest,assert_group_disjoint
from .training import open_run,write_json,metrics,InferencePipeline,finalize_bundle


def original_label(value):
    return {'ham':'benign','spam':'spam','smishing':'scam'}[value.strip().casefold()]


def overlap_keys(root,parent):
    """Index the four task payloads, never treating quarantine CSV as model data."""
    cache=Path(root)/'processed/overlap_indexes';cache.mkdir(exist_ok=True)
    normalization_sha=file_digest(Path(__file__).with_name('data_audit.py'))
    exact=set();templates=set()
    for task in ('message','transcript','email','url'):
        entry=parent['payloads'][task];source=Path(entry['path'])
        if file_digest(source)!=entry['sha256']: raise ValueError('Task payload changed: '+task)
        name=entry['sha256']+'_'+normalization_sha[:12]
        index=cache/(name+'.parquet');meta=cache/(name+'.json')
        valid=False
        if index.exists() and meta.exists():
            state=json.loads(meta.read_text(encoding='utf-8'))
            valid=state.get('source_sha256')==entry['sha256'] and state.get('normalization_sha256')==normalization_sha and file_digest(index)==state.get('index_sha256')
        if valid:
            keys=pd.read_parquet(index)
        else:
            frame=pd.read_parquet(source,columns=['text'])
            keys=pd.DataFrame({'exact':frame.text.map(lambda text:digest(normalized_text(text))),
                               'template':frame.text.map(lambda text:digest(template_text(text)))})
            temporary=index.with_suffix('.partial');keys.to_parquet(temporary,index=False);temporary.replace(index)
            write_json(meta,{'source_sha256':entry['sha256'],'normalization_sha256':normalization_sha,'index_sha256':file_digest(index)})
        exact.update(keys.exact);templates.update(keys.template)
        print('Verified overlap index:',task,len(keys),flush=True)
    return exact,templates


def prepare_revision(root,repo):
    root=Path(root); repo=Path(repo)
    pointer=json.loads((root/'processed/LATEST.json').read_text(encoding='utf-8'))
    assert file_digest(Path(pointer['manifest']))==pointer['manifest_sha256']
    parent=json.loads(Path(pointer['manifest']).read_text(encoding='utf-8'))
    payload=parent['payloads']['message']
    assert file_digest(Path(payload['path']))==payload['sha256']
    base=pd.read_parquet(payload['path'])
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    version='message_contrast_'+stamp
    folder=root/'processed'/version; folder.mkdir()
    splits=root/'splits'/version; splits.mkdir()
    source=root/'datasets/messages/mendeley_smishing_original/extracted/Dataset_5971.csv'
    author=pd.read_csv(source)
    if list(author.columns)!=['LABEL','TEXT','URL','EMAIL','PHONE']: raise ValueError('Unexpected original SMS schema')
    author['normalized']=author.TEXT.map(normalized_text)
    author['mapped']=author.LABEL.map(original_label)
    matches=base.assign(normalized=base.text.map(normalized_text)).merge(author[['normalized','mapped']].drop_duplicates(),on='normalized')
    disagreement=matches[matches.label!=matches.mapped]
    disagreement[['record_id','source','source_file','source_row','partition','label','mapped','intent','text']].to_csv(folder/'original_author_label_disagreements.csv',index=False)
    # Disagreement between imperfect publishers is review evidence, not automatic relabelling.
    warning=base.text.str.contains(r'(?i)never share|do not share|don.t share',regex=True,na=False)
    base.loc[warning&base.label.ne('benign'),['record_id','partition','source','label','intent','text']].to_csv(folder/'warning_phrase_label_review.csv',index=False)
    seen_exact,seen_template=overlap_keys(root,parent)
    seeds_path=repo/'ml/config/message_contrast_seeds.json'
    seeds=json.loads(seeds_path.read_text(encoding='utf-8'))
    (folder/'message_contrast_seeds.json').write_text(json.dumps(seeds,indent=2,ensure_ascii=False),encoding='utf-8')
    prefixes={'English':['','Notice: ','Message: '],'Hindi':['','सूचना: ','संदेश: '],
              'Gujarati':['','સૂચના: ','સંદેશ: '],'Hinglish':['','Notice: ','Message: ']}
    # All languages, paraphrases and opposite-label contrasts within a topic share one group.
    forbidden={row['family'] for row in seeds['rows'] for text in row['texts'].values()
               if digest(normalized_text(text)) in seen_exact or digest(template_text(text)) in seen_template}
    generated=[]
    for row in seeds['rows']:
        family=row['family']
        if family in forbidden: continue
        partition='val' if family=='parcel' else 'test' if family=='loan' else 'train'
        group='contrast-family:'+family
        for language,body in row['texts'].items():
            for number,prefix in enumerate(prefixes[language]):
                text=prefix+body
                generated.append(dict(record_id=digest('contrast-v1:'+family+':'+row['label']+':'+language+':'+str(number)),
                    text=text,label=row['label'],source='Satark_AI_authored_contrast_v1',task='message',
                    source_file=str(folder/'message_contrast_seeds.json'),source_row=len(generated)+1,
                    language=language,origin='synthetic_contrast_v1',original_split=partition,intent=None,
                    raw_label=row['label'],exact_hash=digest(normalized_text(text)),group_id=group,partition=partition))
    synthetic=pd.DataFrame(generated)
    # New original-author content is reserved, never inserted into development.
    external=[]; seen_new=set()
    for number,row in enumerate(author.itertuples(),1):
        template=template_text(row.TEXT); exact=normalized_text(row.TEXT)
        if digest(exact) in seen_exact or digest(template) in seen_template or template in seen_new: continue
        if any(template==template_text(t) for t in synthetic.text): continue
        seen_new.add(template)
        external.append(dict(record_id=digest('mendeley-original-v1:'+str(number)),text=row.TEXT,label=row.mapped,
            source='Mendeley_original_nonoverlap',task='message',source_file=str(source.relative_to(root)),source_row=number,
            language='English',origin='author_collected_source',original_split='external',intent=None,raw_label=row.LABEL,
            exact_hash=digest(exact),group_id='mendeley-reserved:'+digest(template),partition='external'))
    revised=pd.concat([base,synthetic,pd.DataFrame(external)],ignore_index=True)
    assert revised.record_id.is_unique
    assert_group_disjoint(revised)
    path=folder/'message.parquet'; revised.to_parquet(path,index=False)
    split=splits/'message_splits.csv'
    revised[['record_id','group_id','partition','source','language','label','origin']].to_csv(split,index=False)
    manifest=copy.deepcopy(parent);manifest.update(version=version,created_at_utc=datetime.now(timezone.utc).isoformat(),parent_manifest=pointer)
    manifest['payloads']['message']={'path':str(path),'sha256':file_digest(path),'split_path':str(split),'split_sha256':file_digest(split)}
    manifest['task_summaries']['message']={'rows':len(revised),'groups':int(revised.group_id.nunique()),
        'partitions':{str(p):g.label.value_counts().to_dict() for p,g in revised.groupby('partition')},
        'sources':revised.source.value_counts().to_dict()}
    audit={'original_author_rows':len(author),'original_author_exact_matches':len(matches),
        'label_disagreements_for_review':len(disagreement),'warning_nonbenign_review_rows':int((warning&base.label.ne('benign')).sum()),
        'automatic_relabels':0,'base_rows_removed':0,'synthetic_rows':len(synthetic),'synthetic_family_count':int(synthetic.group_id.nunique()),
        'synthetic_families_excluded_for_overlap':sorted(forbidden),'reserved_author_rows':len(external),
        'reserved_author_label_counts':pd.DataFrame(external).label.value_counts().to_dict(),
        'overlap_policy':'Exact NFKC/casefold and template exclusion against all existing task partitions; residual semantic duplicates may remain. Original source overlaps substantially with known UCI/ScamShield; this is not an unseen-author-source claim.',
        'training_weight':'Synthetic samples receive fixed weight 5; original samples weight 1. No source/label metadata used as features.',
        'synthetic_status':'AI-authored translated development augmentation, not expert-verified Gujarati or independent performance evidence.',
        'source_hashes':{'original_author_csv':file_digest(source),'seed_json':file_digest(seeds_path)},
        'partition_counts':revised.groupby(['partition','origin']).size().to_string()}
    manifest['message_revision']=audit
    manifest.setdefault('partition_exposure',{})['message']={
        'test':'Original task test already observed; synthetic loan-family stress data is novel grouped AI-authored content, not independent real-world validation.',
        'external':'Reserved exact/template-disjoint original-author content only; underlying source overlaps known corpora and near duplicates remain possible. No model outcomes used in selection.'}
    target=folder/'audit_manifest.json';write_json(target,manifest)
    revision={'version':version,'manifest':str(target),'manifest_sha256':file_digest(target)}
    write_json(folder/'revision_pointer.json',revision);write_json(folder/'revision_audit.json',audit)
    print(json.dumps({'revision':revision,'audit':audit},indent=2),flush=True)
    return revision


class NormalizeMessage(BaseEstimator,TransformerMixin):
    def fit(self,X,y=None): return self
    def transform(self,X):
        return [re.sub(r"\bdon['’]?t\b",'do not',normalized_text(text)) for text in X]


def indic_tokens(text):
    # Preserve Devanagari/Gujarati combining marks, which default \w splits apart.
    return re.sub(r'[^\w\u0900-\u097f\u0a80-\u0aff]+',' ',text.replace('।',' ').replace('॥',' ')).split()


def revision_pipeline():
    word=TfidfVectorizer(tokenizer=indic_tokens,token_pattern=None,lowercase=False,ngram_range=(1,2),
        max_features=40000,min_df=2,max_df=.995,sublinear_tf=True,dtype=np.float32)
    char=TfidfVectorizer(analyzer='char',lowercase=False,ngram_range=(3,5),max_features=50000,min_df=3,
        max_df=.995,sublinear_tf=True,dtype=np.float32)
    return Pipeline([('normalize',NormalizeMessage()),('tfidf',FeatureUnion([('word',word),('char',char)])),
        ('classifier',LogisticRegression(C=2.,class_weight='balanced',max_iter=300,tol=1e-3,random_state=42))])


def open_revision_run(root,pointer):
    run=open_run(root,'message')
    assert file_digest(Path(pointer['manifest']))==pointer['manifest_sha256']
    manifest=json.loads(Path(pointer['manifest']).read_text(encoding='utf-8'))
    assert file_digest(Path(manifest['payloads']['message']['path']))==manifest['payloads']['message']['sha256']
    data=pd.read_parquet(manifest['payloads']['message']['path']);assert_group_disjoint(data)
    data['target']=data.label.astype(str)
    run.update(data=data,manifest=manifest,pointer=pointer,partition_exposure=manifest['partition_exposure']['message'])
    run['code_snapshot']['message_revision.py']=file_digest(Path(__file__))
    config=json.loads((run['path']/'run_config.json').read_text(encoding='utf-8'))
    config.update(dataset_version=manifest['version'],dataset_manifest_sha256=pointer['manifest_sha256'],
        code_snapshot=run['code_snapshot'],partition_exposure=run['partition_exposure'],
        recipe='Fixed C2 balanced logistic, Unicode/Indic word and character TF-IDF; synthetic training weight 5.',
        selection='Single predeclared revised recipe; five grouped folds, full refit. No parameter search on observed failures or reserved author source.',
        development_gates={'natural_validation_macro_f1_min':.94,'synthetic_validation_macro_f1_min':.80,'natural_benign_false_alarm_max':.05})
    write_json(run['path']/'run_config.json',config)
    print(json.dumps({'run_id':run['run_id'],'revision':pointer,'predeclared_development_gates':config['development_gates']},indent=2),flush=True)
    return run


def sample_weights(frame):
    return np.where(frame.origin.eq('synthetic_contrast_v1'),5.,1.)


def revision_cv(run):
    train=run['data'][run['data'].partition.eq('train')].reset_index(drop=True)
    folds=list(StratifiedGroupKFold(n_splits=5,shuffle=True,random_state=42).split(train.text,train.target,train.group_id))
    assignments=np.full(len(train),-1);scores=[]
    for number,(fit,val) in enumerate(folds,1):
        assert not set(train.iloc[fit].group_id)&set(train.iloc[val].group_id)
        assignments[val]=number-1;model=revision_pipeline();started=time.perf_counter()
        with threadpool_limits(limits=4):
            model.fit(train.iloc[fit].text.tolist(),train.iloc[fit].target.to_numpy(),classifier__sample_weight=sample_weights(train.iloc[fit]))
            predicted=model.predict(train.iloc[val].text.tolist())
        scores.append(float(f1_score(train.iloc[val].target,predicted,average='macro')))
        print(f'Revised message fold {number}/5 macro-F1={scores[-1]:.6f}, seconds={time.perf_counter()-started:.1f}',flush=True)
        write_json(run['path']/'revision_cv_progress.json',{'scores':scores,'completed_folds':len(scores),'total_folds':5})
    pd.DataFrame({'record_id':train.record_id,'group_id':train.group_id,'fold':assignments}).to_csv(run['path']/'cv_folds.csv',index=False)
    run['selection']={'selected':'unicode_contrast_word_char','selection_data':'Fixed predeclared recipe; train-only grouped CV',
        'candidates':{'unicode_contrast_word_char':{'fold_macro_f1':scores,'mean_macro_f1':float(np.mean(scores)),'fold_count':5}}}
    write_json(run['path']/'selection.json',run['selection']);return run['selection']


def revision_fit(run):
    data=run['data'];train=data[data.partition.eq('train')];val=data[data.partition.eq('val')]
    model=revision_pipeline();started=time.perf_counter()
    with threadpool_limits(limits=4):
        model.fit(train.text.tolist(),train.target.to_numpy(),classifier__sample_weight=sample_weights(train))
        p=model.predict_proba(val.text.tolist());pred=model.predict(val.text.tolist())
    wrapped=InferencePipeline(model,.5,'scam',run['run_id'])
    report=metrics(val.target.to_numpy(),pred,p,model.classes_,'scam')
    natural=~val.origin.eq('synthetic_contrast_v1').to_numpy();synthetic=~natural
    report['natural_validation']=metrics(val.target.to_numpy()[natural],pred[natural],p[natural],model.classes_,'scam')
    report['synthetic_validation']=metrics(val.target.to_numpy()[synthetic],pred[synthetic],p[synthetic],model.classes_,'scam')
    benign=natural&val.target.eq('benign').to_numpy()
    report.update(threshold=.5,fit_seconds=time.perf_counter()-started,untrained_labels=[],
        natural_benign_false_alarm=float(np.mean(pred[benign]!='benign')),
        threshold_selection='Multiclass argmax fixed; no threshold tuning on tests.')
    report['development_gates_passed']=report['natural_validation']['macro_f1']>=.94 and report['synthetic_validation']['macro_f1']>=.80 and report['natural_benign_false_alarm']<=.05
    run['model']=wrapped;run['validation']=report
    write_json(run['path']/'validation_metrics.json',report);joblib.dump(wrapped,run['path']/'development_pipeline.joblib',compress=3)
    print(json.dumps({key:report[key] for key in ('macro_f1','natural_benign_false_alarm','development_gates_passed','fit_seconds')},indent=2),flush=True)
    print('Natural validation macro-F1:',report['natural_validation']['macro_f1'],'Synthetic validation macro-F1:',report['synthetic_validation']['macro_f1'],flush=True)
    return report


def revision_finalize(run):
    if not run['validation']['development_gates_passed']: raise ValueError('Development gates failed; preserve external source unscored')
    result=finalize_bundle(run)
    review={'run_id':run['run_id'],'deployment_eligible':True,'decision':'research_candidate_pending_explicit_selection',
        'production_quality_claim':False,'synthetic_augmentation':True,
        'limits':'No independent natural Gujarati validation; original task test already observed; new author content is template-disjoint but underlying source overlaps known corpora. No automatic promotion to registry.'}
    write_json(run['root']/'trained_models/quality_reviews'/(run['run_id']+'.json'),review)
    return result
