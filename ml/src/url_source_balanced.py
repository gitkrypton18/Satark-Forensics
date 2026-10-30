"""Representative multi-source URL development and an unseen author-source holdout.

The old observed DeepURLBench subsets remain protected and are never trained on.
Other raw author-dataset records may now support research-only development under
CC BY-NC terms, explicitly revising the earlier whole-corpus evaluation-only plan.
"""
from pathlib import Path
from datetime import datetime,timezone
from urllib.parse import urlsplit
import json
import numpy as np
import pandas as pd
from .data_audit import canonical_url,digest,file_digest,clean_task,fold_for_group,assert_group_disjoint,_task_summary,verify_saved_version
from .training import write_json


def prepare_sources(root):
    import pyarrow.parquet as pq
    import tldextract
    from .url_redevelopment import normalize_benchmark_batch,retain_candidates
    from .url_robust_data import scheme_free
    root=Path(root); pointer=json.loads((root/'processed/LATEST.json').read_text(encoding='utf-8'))
    assert file_digest(Path(pointer['manifest']))==pointer['manifest_sha256']
    parent=json.loads(Path(pointer['manifest']).read_text(encoding='utf-8'))
    extract=tldextract.TLDExtract(suffix_list_urls=((root/'threat_intel/public_suffix/public_suffix_list.dat').as_uri(),),
        cache_dir=False,fallback_to_snapshot=False,include_psl_private_domains=True)
    def domain(canonical):
        host=urlsplit(canonical).hostname or ''; item=extract(host)
        return '.'.join(v for v in (item.domain,item.suffix) if v) or host
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    folder=root/'processed'/('source_balanced_draft_'+stamp); folder.mkdir(parents=True)
    acquisition=json.loads((root/'benchmarks/url_phish/acquisition.json').read_text(encoding='utf-8'))
    source=Path(acquisition['path']); assert file_digest(source)==acquisition['sha256']
    raw=pd.read_csv(source); external=[]; rejected=[]; relative=source.relative_to(root).as_posix()
    for item in raw.itertuples():
        try:
            if not isinstance(item.url,str) or item.label not in (0,1): raise ValueError('Invalid record')
            canonical=canonical_url(item.url); group=domain(canonical)
            external.append(dict(record_id=digest(relative+':'+str(item.Index+2)),text=item.url,canonical_url=canonical,
                domain=group,exact_hash=digest(scheme_free(item.url)),group_id='domain:'+group,
                source='URL_Phish_2026_author_holdout',source_file=relative,source_row=int(item.Index+2),label='phishing' if item.label==1 else 'benign',
                raw_label=str(item.label),task='url',partition='external',original_split='',language='unknown',origin='unknown',intent=''))
        except (ValueError,UnicodeError): rejected.append({'source_file':relative,'source_row':int(item.Index+2),'reason':'invalid_author_holdout_url'})
    reserved_domains={item['domain'] for item in external}
    external,external_cleaning=clean_task(pd.DataFrame(external))
    # Independent domain-diverse balanced evaluation, selected before any model scoring.
    external=external.sort_values('record_id').drop_duplicates(['domain','label'])
    count=min(10000,int(external.groupby('label').size().min()))
    if count<1000: raise ValueError('Insufficient fresh author-source domains')
    external=external.groupby('label',sort=True).head(count).reset_index(drop=True)
    parent_frame=pd.read_parquet(parent['payloads']['url']['path'])
    prior_file=Path(parent['url_redevelopment']['observed_benchmark_domains_path'])
    prior=pd.read_parquet(prior_file,columns=['domain','partition'])
    protected=set(parent_frame[parent_frame.partition=='external'].domain)|set(prior[prior.partition=='external'].domain)
    old=parent_frame[parent_frame.partition!='external'].copy()
    old=old[~old.domain.isin(reserved_domains|protected)].copy()
    benchmark=root/'benchmarks/deepurlbench/urls_without_dns.parquet'
    expected=json.loads((benchmark.parent/'acquisition.json').read_text(encoding='utf-8'))['expected_sha256']
    assert file_digest(benchmark)==expected
    pools={'benign':pd.DataFrame(),'phishing':pd.DataFrame()}; offset=0
    for i,batch in enumerate(pq.ParquetFile(benchmark).iter_batches(batch_size=250000,columns=['url','label','first_seen'])):
        frame=normalize_benchmark_batch(batch.to_pandas(),offset); offset+=len(frame)
        frame=frame[frame.label.isin(pools)&frame.url.notna()].copy()
        frame['selection_hash']=pd.util.hash_pandas_object('development-v4:'+frame.url,index=False,hash_key='0123456789123456').to_numpy()
        for label in pools: pools[label]=retain_candidates(pools[label],frame[frame.label==label],300000)
        if (i+1)%10==0: print(f'Representative development sampling scanned {offset:,} raw rows; no model scoring',flush=True)
    rows=[]; deep_relative=benchmark.relative_to(root).as_posix(); invalid_deep_candidates=0
    for label,pool in pools.items():
        for item in pool.itertuples():
            try:
                canonical=canonical_url(item.url); group=domain(canonical)
                if group in reserved_domains or group in protected: continue
                rows.append(dict(record_id=digest(deep_relative+':'+str(item.source_row)),text=item.url,canonical_url=canonical,
                    domain=group,exact_hash=digest(scheme_free(item.url)),group_id='domain:'+group,
                    source='DeepURLBench_research_development',source_file=deep_relative,source_row=int(item.source_row),
                    label=label,raw_label=label,task='url',partition=fold_for_group('domain:'+group),original_split='',
                    language='unknown',origin='unknown',intent='',selection_hash=int(item.selection_hash)))
            except (ValueError,UnicodeError): invalid_deep_candidates+=1
    deep=pd.DataFrame(rows).sort_values('selection_hash').groupby(['domain','label'],sort=False).head(3)
    deep=deep.groupby('label',sort=True).head(100000).drop(columns='selection_hash')
    combined=pd.concat([old,deep],ignore_index=True)
    combined['exact_hash']=combined.text.map(lambda v:digest(scheme_free(v)))
    combined,cleaning=clean_task(combined)
    combined['partition']=combined.group_id.map(fold_for_group)
    # Domain/source diversity cap applies to development/diagnostic selection, not the fresh external sample.
    combined=combined.sort_values('record_id').groupby(['group_id','label'],sort=False).head(3)
    combined=combined.groupby(['source','label','partition'],sort=True).head(40000)
    combined=pd.concat([combined,external],ignore_index=True).sort_values('record_id').reset_index(drop=True)
    assert not set(combined[combined.partition!='external'].domain)&reserved_domains
    assert not set(combined[combined.partition!='external'].domain)&protected
    assert_group_disjoint(combined); assert combined.record_id.is_unique and combined.exact_hash.is_unique
    version='source_balanced_'+stamp; processed=root/'processed'/version; processed.mkdir()
    splits=root/'splits'/version; splits.mkdir()
    path=processed/'url.parquet'; combined.to_parquet(path,index=False)
    split=splits/'url_splits.csv'; combined[['record_id','source','source_file','source_row','group_id','exact_hash','partition','label']].to_csv(split,index=False)
    quarantine=pd.concat([pd.read_csv(parent['payloads']['quarantine']['path']),pd.DataFrame(rejected)],ignore_index=True)
    quarantine_path=processed/'quarantine.csv'; quarantine.to_csv(quarantine_path,index=False)
    manifest=json.loads(Path(pointer['manifest']).read_text(encoding='utf-8'))
    manifest.update(version=version,parent_manifest=pointer,created_at_utc=datetime.now(timezone.utc).isoformat())
    manifest['payloads']['url']={'path':str(path),'sha256':file_digest(path),'split_path':str(split),'split_sha256':file_digest(split)}
    manifest['payloads']['quarantine']={'path':str(quarantine_path),'sha256':file_digest(quarantine_path)}
    manifest['rejected_rows']=len(quarantine)
    manifest['source_reports'].append({'path':relative,'bytes':source.stat().st_size,'sha256':file_digest(source),'parsed':len(raw),
        'accepted':len(external),'rejected':len(rejected),'labels':raw.label.value_counts().to_dict(),'columns':raw.columns.tolist(),'role':'Fresh author-source reserved evaluation only; publisher CC BY 4.0.'})
    for item in manifest['source_reports']:
        if item['path']==deep_relative:
            item.update(accepted=len(deep),role='Research-only sampled development excluding all prior observed holdout domains and entire new URL-Phish domain set. Candidate filtering is sampling, not a claim every raw row is valid. CC BY-NC restrictions apply to this training route.')
    manifest['task_summaries']['url']=_task_summary(combined)
    manifest['partition_exposure']['url']={'test':'Diagnostic legacy/DeepURLBench domain-hash holdout; source-level behavior already observed. Not a new-source claim.',
        'external':'Previously unscored URL-Phish author source; all its domains excluded from development. Balanced/domain-diverse sample, not deployment prevalence. CC BY 4.0.'}
    manifest['url_source_balance']={'development_originals_preserved':True,'deep_new_records':len(deep),'prior_protected_domains':len(protected),
        'new_author_reserved_domains':len(reserved_domains),'invalid_deep_sampling_candidates':invalid_deep_candidates,'external_cleaning':external_cleaning,'external_per_class':count,'combined_cleaning':cleaning,
        'policy_revision':'Earlier DeepURLBench whole-corpus evaluation-only policy is revised for v4 research development; every previously reserved/scored subset remains excluded by domain. Do not claim commercial model clearance or an unseen DeepURLBench source.'}
    manifest['split_policy']='Text payloads unchanged. Multi-source URL domain-hash splits, per-domain and source/label caps; new author source reserved entirely. Prior observed holdout domains permanently excluded from training.'
    destination=processed/'audit_manifest.json'; write_json(destination,manifest)
    result=verify_saved_version(root,version)
    assert len(quarantine)==sum(r['rejected'] for r in manifest['source_reports'])
    write_json(root/'processed/LATEST.json',{'version':version,'manifest':str(destination),'manifest_sha256':file_digest(destination)})
    print(json.dumps({'verification':result,'url_summary':manifest['task_summaries']['url'],'balance':manifest['url_source_balance']},indent=2),flush=True)
    return result
