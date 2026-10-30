"""Scheme-neutral URL redevelopment with original-source provenance and fresh domains.

DeepURLBench source-level performance has already been observed. The additional
holdout below has unscored URLs/domains, but must not be called a new unseen source.
It is never used for training or validation, and CC BY-NC restrictions apply.
"""
from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import urlsplit, urlunsplit
import json
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import tldextract
from .data_audit import canonical_url, digest, file_digest, fold_for_group, clean_task, assert_group_disjoint, _task_summary, verify_saved_version
from .url_redevelopment import normalize_benchmark_batch, retain_candidates
from .training import write_json


def scheme_free(value: str) -> str:
    p=urlsplit(canonical_url(value))
    return urlunsplit(('',p.netloc,p.path,p.query,''))[2:]


def prepare_development(root: str | Path) -> dict:
    root=Path(root)
    pointer=json.loads((root/'processed/LATEST.json').read_text(encoding='utf-8'))
    assert file_digest(Path(pointer['manifest']))==pointer['manifest_sha256']
    parent=json.loads(Path(pointer['manifest']).read_text(encoding='utf-8'))
    original=pd.read_parquet(parent['payloads']['url']['path'])
    observed=original[original.partition=='external'].copy()
    legacy=original[original.partition!='external'].copy()
    source=root/'datasets/url/training/Kaggle_malicious_urls/malicious_phish.csv'
    acquisition=json.loads((source.parent/'acquisition.json').read_text(encoding='utf-8'))
    assert acquisition['status']=='downloaded_crc_verified'
    frame=pd.read_csv(source)
    frame['source_row']=np.arange(2,len(frame)+2)
    extract=tldextract.TLDExtract(suffix_list_urls=((root/'threat_intel/public_suffix/public_suffix_list.dat').as_uri(),),
        cache_dir=False,fallback_to_snapshot=False,include_psl_private_domains=True)
    def domain(value):
        host=urlsplit(value).hostname or ''
        result=extract(host)
        return '.'.join(x for x in (result.domain,result.suffix) if x) or host
    rows=[]
    rejected=[]
    excluded_labels=frame[~frame.type.isin(['benign','phishing'])].type.value_counts().to_dict()
    relative=source.relative_to(root).as_posix()
    for item in frame[frame.type.isin(['benign','phishing'])].itertuples():
        try:
            canonical=canonical_url(item.url)
            group=domain(canonical)
            rows.append(dict(record_id=digest(relative+':'+str(item.source_row)),text=item.url,
                canonical_url=canonical,domain=group,exact_hash=digest(scheme_free(item.url)),group_id='domain:'+group,
                source='Kaggle_sid321axn',source_file=relative,source_row=int(item.source_row),
                label=item.type,raw_label=item.type,task='url',partition='',original_split='',
                language='unknown',origin='unknown',intent=''))
        except (ValueError,UnicodeError,TypeError):
            rejected.append({'source_file':relative,'source_row':int(item.source_row),'reason':'invalid_http_url'})
    supplemental=pd.DataFrame(rows)
    overlap=supplemental.domain.isin(set(observed.domain))
    supplemental=supplemental[~overlap].copy()
    combined=pd.concat([legacy,supplemental],ignore_index=True)
    combined['exact_hash']=combined.text.map(lambda v:digest(scheme_free(v)))
    combined,cleaning=clean_task(combined)
    combined['partition']=combined.group_id.map(fold_for_group)
    assert_group_disjoint(combined)
    assert not set(combined.domain)&set(observed.domain)
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    folder=root/'processed'/('robust_url_draft_'+stamp)
    folder.mkdir(parents=True,exist_ok=False)
    path=folder/'development.parquet'
    combined.to_parquet(path,index=False)
    pd.DataFrame(rejected,columns=['source_file','source_row','reason']).to_csv(folder/'supplemental_quarantine.csv',index=False)
    context={'root':str(root),'folder':str(folder),'parent_manifest':pointer,
        'development_path':str(path),'development_sha256':file_digest(path),
        'observed_benchmark_domains_path':parent['payloads']['url']['path'],
        'supplemental_source':{'path':relative,'bytes':source.stat().st_size,'sha256':file_digest(source),
            'parsed':len(frame),'accepted':len(supplemental),'rejected':len(rejected),
            'labels':frame.type.value_counts().to_dict(),'columns':frame.columns.tolist(),
            'role':'Supplemental benign/phishing development; malware/defacement excluded; publisher CC0, aggregated-source terms require review.'},
        'cleaning':cleaning,'excluded_non_target_labels':excluded_labels,'observed_external_domain_overlap_excluded':int(overlap.sum()),
        'summary':_task_summary(combined),'policy':{
            'features':'Scheme-neutral host/path/query only; no scheme and no source metadata features.',
            'missing_scheme':'canonical parser assumes HTTP for parsing only; scheme removed before learned features.',
            'split':'Deterministic domain-group hash 80/10/10. Legacy-source test evidence was observed; this test is diagnostic.',
            'external':'Fresh unscored domain-disjoint DeepURLBench sample, source-level performance previously observed. No training/tuning on it.',
            'predeclared_external_sampling':'Seeded URL-hash salt robust-v3, cap 200000 unique raw URLs/class, exclude all development and old benchmark domains, one per domain/class, up to 5000/class. No score-based selection.'}}
    write_json(folder/'development_manifest.json',context)
    print(json.dumps({'context':str(folder/'development_manifest.json'),'summary':context['summary'],
        'cleaning':cleaning,'excluded_non_target_labels':excluded_labels,'observed_external_domain_overlap_excluded':int(overlap.sum())},indent=2),flush=True)
    return context


def freeze_additional_holdout(context: dict) -> dict:
    root=Path(context['root']); folder=Path(context['folder'])
    assert file_digest(Path(context['development_path']))==context['development_sha256']
    development=pd.read_parquet(context['development_path'],columns=['domain'])
    previous=pd.read_parquet(context['observed_benchmark_domains_path'],columns=['domain','partition'])
    excluded=set(development.domain)|set(previous[previous.partition=='external'].domain)
    source=root/'benchmarks/deepurlbench/urls_without_dns.parquet'
    acquisition=json.loads((source.parent/'acquisition.json').read_text(encoding='utf-8'))
    assert file_digest(source)==acquisition['expected_sha256']
    extract=tldextract.TLDExtract(suffix_list_urls=((root/'threat_intel/public_suffix/public_suffix_list.dat').as_uri(),),
        cache_dir=False,fallback_to_snapshot=False,include_psl_private_domains=True)
    pools={'benign':pd.DataFrame(),'phishing':pd.DataFrame()}
    total=0
    for i,batch in enumerate(pq.ParquetFile(source).iter_batches(batch_size=250000,columns=['url','label','first_seen'])):
        frame=normalize_benchmark_batch(batch.to_pandas(),total); total+=len(frame)
        frame=frame[frame.label.isin(pools)&frame.url.notna()].copy()
        frame['selection_hash']=pd.util.hash_pandas_object('robust-v3:'+frame.url,index=False,hash_key='0123456789123456').to_numpy()
        for label in pools: pools[label]=retain_candidates(pools[label],frame[frame.label==label],200000)
        if (i+1)%10==0: print(f'Fresh-domain reservation scanned {total:,} rows; no scoring',flush=True)
    selected=[]
    relative=source.relative_to(root).as_posix()
    for label,pool in pools.items():
        records=[]
        for item in pool.itertuples():
            try:
                canonical=canonical_url(item.url)
                host=urlsplit(canonical).hostname or ''
                result=extract(host)
                domain='.'.join(x for x in (result.domain,result.suffix) if x) or host
                if domain in excluded: continue
                records.append(dict(record_id=digest(relative+':'+str(item.source_row)),text=item.url,canonical_url=canonical,
                    domain=domain,exact_hash=digest(scheme_free(item.url)),group_id='domain:'+domain,
                    source='DeepURLBench_fresh_domains_source_observed',source_file=relative,source_row=int(item.source_row),
                    label=label,raw_label=label,task='url',partition='external',original_split='',language='unknown',
                    origin='unknown',intent='',first_seen=str(item.first_seen),selection_hash=int(item.selection_hash)))
            except (ValueError,UnicodeError): continue
        part=pd.DataFrame(records).sort_values('selection_hash').drop_duplicates('domain').head(5000)
        selected.append(part)
    sample=pd.concat(selected,ignore_index=True)
    sample,cleaning=clean_task(sample)
    sample=sample.drop(columns='selection_hash')
    assert sample.groupby('label').size().min()>=1000,'Insufficient fresh-domain support'
    assert not set(sample.domain)&excluded
    path=folder/'fresh_domain_holdout.parquet'; sample.to_parquet(path,index=False)
    result={'path':str(path),'sha256':file_digest(path),'sample_counts':sample.label.value_counts().to_dict(),
        'domains':int(sample.domain.nunique()),'cleaning':cleaning,'scored':False,
        'exposure':'Unscored records/domains, but author-source performance previously observed; not a new-source claim.',
        'license':'CC BY-NC 4.0; research/non-commercial evaluation only. Not used for training.'}
    write_json(folder/'fresh_domain_holdout_manifest.json',result)
    print(json.dumps(result,indent=2),flush=True)
    return result


def publish_version(context: dict,holdout: dict) -> dict:
    root=Path(context['root'])
    pointer=context['parent_manifest']
    assert file_digest(Path(pointer['manifest']))==pointer['manifest_sha256']
    manifest=json.loads(Path(pointer['manifest']).read_text(encoding='utf-8'))
    assert file_digest(Path(context['development_path']))==context['development_sha256']
    assert file_digest(Path(holdout['path']))==holdout['sha256']
    combined=pd.concat([pd.read_parquet(context['development_path']),pd.read_parquet(holdout['path'])],ignore_index=True)
    assert_group_disjoint(combined)
    assert combined.exact_hash.is_unique and combined.record_id.is_unique
    version='robust_url_'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    folder=root/'processed'/version; folder.mkdir(parents=True)
    splits=root/'splits'/version; splits.mkdir(parents=True)
    data=folder/'url.parquet'; combined.to_parquet(data,index=False)
    split=splits/'url_splits.csv'
    combined[['record_id','source','source_file','source_row','group_id','exact_hash','partition','label']].to_csv(split,index=False)
    manifest.update(version=version,parent_manifest=pointer,created_at_utc=datetime.now(timezone.utc).isoformat(),
        url_redevelopment=context,additional_holdout=holdout)
    manifest['payloads']['url']={'path':str(data),'sha256':file_digest(data),'split_path':str(split),'split_sha256':file_digest(split)}
    manifest['source_reports'].append(context['supplemental_source'])
    previous_quarantine=pd.read_csv(manifest['payloads']['quarantine']['path'])
    supplemental_quarantine=pd.read_csv(Path(context['folder'])/'supplemental_quarantine.csv')
    quarantine=pd.concat([previous_quarantine,supplemental_quarantine],ignore_index=True)
    quarantine_path=folder/'quarantine.csv'
    quarantine.to_csv(quarantine_path,index=False)
    manifest['payloads']['quarantine']={'path':str(quarantine_path),'sha256':file_digest(quarantine_path)}
    manifest['rejected_rows']=len(quarantine)
    assert len(quarantine)==sum(s['rejected'] for s in manifest['source_reports'])
    manifest['task_summaries']['url']=_task_summary(combined)
    manifest['partition_exposure']['url']={'test':'Diagnostic domain holdout; legacy source scores already observed. Supplemental test records not previously scored.',
        'external':holdout['exposure']+' Balanced/domain-diverse research evaluation, not deployment prevalence.'}
    manifest['split_policy']='Text payloads unchanged. URL development augmented by published benign/phishing URLs, scheme-neutral exact deduplication, domain-hash 80/10/10. Additional external domains reserved before training; benchmark never used for training.'
    path=folder/'audit_manifest.json'; write_json(path,manifest)
    result=verify_saved_version(root,version)
    write_json(root/'processed/LATEST.json',{'version':version,'manifest':str(path),'manifest_sha256':file_digest(path)})
    print(json.dumps(result,indent=2),flush=True)
    return result
