"""Predeclared independent benchmark sampling and observed-source redevelopment.

All v1 sources have now been performance-observed. They may support development,
but their revised holdouts are labelled diagnostic rather than newly untouched.
DeepURLBench is research/non-commercial only and is never used to tune a model.
"""
from __future__ import annotations
import json
import shutil
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import tldextract
from .data_audit import (canonical_url, digest, file_digest, fold_for_group, clean_task,
                         assert_group_disjoint, _task_summary, verify_saved_version)
from .training import write_json


def normalize_benchmark_batch(frame: pd.DataFrame, offset: int) -> pd.DataFrame:
    """Arrow may restore dictionary labels as pandas Categorical, including nulls."""
    frame=frame.copy()
    frame['label']=frame['label'].astype('string')
    frame['source_row']=np.arange(offset+1,offset+len(frame)+1)
    return frame


def retain_candidates(pool: pd.DataFrame, incoming: pd.DataFrame, cap: int) -> pd.DataFrame:
    """Repeated identical source URLs must not crowd out distinct candidates."""
    return pd.concat([pool,incoming],ignore_index=True).drop_duplicates('url').nsmallest(cap,'selection_hash')


def sample_benchmark(resource_root: str | Path) -> dict:
    root=Path(resource_root)
    acquisition=json.loads((root/'benchmarks/deepurlbench/acquisition.json').read_text(encoding='utf-8'))
    if acquisition['status']!='downloaded_publisher_hash_verified':
        raise ValueError('Publisher-hash-verified benchmark required')
    source=Path(acquisition['local_path'])
    assert file_digest(source)==acquisition['expected_sha256']
    pointer=json.loads((root/'processed/LATEST.json').read_text(encoding='utf-8'))
    parent=json.loads(Path(pointer['manifest']).read_text(encoding='utf-8'))
    legacy=pd.read_parquet(parent['payloads']['url']['path'],columns=['domain'])
    known_domains=set(legacy.domain)
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    output=root/'processed/benchmark_samples'/('deepurlbench_'+stamp)
    output.mkdir(parents=True,exist_ok=False)
    policy={'source_sha256':acquisition['expected_sha256'],'parent_manifest':pointer,
        'selection':'stream all rows; deduplicate raw URLs within each label and retain smallest stable pandas URL hashes, up to 100000 candidates per benign/phishing label; exclude all legacy domains; deduplicate canonicals/conflicts; at most one URL per domain per class; select at most 10000 per class by the same hash.',
        'pandas_hash_key':'0123456789123456','pandas_version':pd.__version__,'batch_rows':250000,
        'candidate_cap_per_class':100000,'sample_cap_per_class':10000,
        'licensing':'CC BY-NC 4.0, research/non-commercial restrictions; no model training on this benchmark.',
        'prevalence_note':'Balanced/domain-diverse sample, not deployment prevalence. Preserve raw first_seen dates; no chronological train/test guarantee across legacy sources.',
        'scoring_state':'not_scored; freeze before any candidate sees benchmark outcomes'}
    write_json(output/'sampling_policy.json',policy)
    pools={'benign':pd.DataFrame(),'phishing':pd.DataFrame()}
    counts=Counter()
    offset=0
    parquet=pq.ParquetFile(source)
    earliest,latest=None,None
    for i,batch in enumerate(parquet.iter_batches(batch_size=250000,columns=['url','label','first_seen'])):
        frame=normalize_benchmark_batch(batch.to_pandas(),offset)
        offset+=len(frame)
        counts.update(frame.label.fillna('<missing>').astype(str).value_counts().to_dict())
        lo,hi=frame.first_seen.min(),frame.first_seen.max()
        if pd.notna(lo): earliest=lo if earliest is None else min(earliest,lo)
        if pd.notna(hi): latest=hi if latest is None else max(latest,hi)
        frame=frame[frame.label.isin(pools)&frame.url.notna()].copy()
        frame['selection_hash']=pd.util.hash_pandas_object(frame.url,index=False,hash_key=policy['pandas_hash_key']).to_numpy()
        for label in pools:
            part=frame[frame.label==label]
            pools[label]=retain_candidates(pools[label],part,policy['candidate_cap_per_class'])
        if (i+1)%5==0:
            print(f'Benchmark sampling scanned {offset:,}/{parquet.metadata.num_rows:,} rows; no model scoring',flush=True)
    extract=tldextract.TLDExtract(suffix_list_urls=((root/'threat_intel/public_suffix/public_suffix_list.dat').as_uri(),),
                                  cache_dir=False,fallback_to_snapshot=False,include_psl_private_domains=True)
    selected=[]
    invalid=0
    for source_label,pool in pools.items():
        records=[]
        for item in pool.itertuples():
            try:
                canonical=canonical_url(item.url)
                host=urlsplit(canonical).hostname or ''
                suffix=extract(host)
                domain='.'.join(p for p in (suffix.domain,suffix.suffix) if p) or host
                if domain in known_domains:
                    continue
            except (ValueError,UnicodeError):
                invalid+=1
                continue
            relative=source.relative_to(root).as_posix()
            records.append(dict(record_id=digest(relative+':'+str(item.source_row)),text=item.url,
                canonical_url=canonical,domain=domain,exact_hash=digest(canonical),group_id='domain:'+domain,
                source='DeepURLBench_research_holdout',source_file=relative,source_row=int(item.source_row),
                label='benign' if source_label=='benign' else 'phishing',raw_label=source_label,
                task='url',partition='external',original_split='',language='unknown',origin='unknown',intent='',
                first_seen=str(item.first_seen),selection_hash=int(item.selection_hash)))
        chosen=pd.DataFrame(records)
        if chosen.empty:
            raise ValueError('No independent benchmark domains for '+source_label)
        selected.append(chosen.sort_values('selection_hash').drop_duplicates('domain').head(policy['sample_cap_per_class']))
    sample=pd.concat(selected,ignore_index=True)
    sample,cleaning=clean_task(sample)
    sample.drop(columns='selection_hash',inplace=True)
    assert not set(sample.domain)&known_domains
    assert_group_disjoint(sample)
    if sample.groupby('label').size().min()<500:
        raise ValueError('Insufficient independent per-class benchmark coverage; do not silently score a tiny set')
    path=output/'benchmark_sample.parquet'
    sample.to_parquet(path,index=False)
    result={'sample_path':str(path),'sample_sha256':file_digest(path),'policy_path':str(output/'sampling_policy.json'),
        'parent_manifest':pointer,'acquisition':acquisition,'raw_label_counts':dict(counts),
        'raw_first_seen_min':str(earliest),'raw_first_seen_max':str(latest),'invalid_candidates':invalid,
        'sample_counts':sample.label.value_counts().to_dict(),'sample_domain_count':int(sample.domain.nunique()),
        'sample_cleaning':cleaning,'benchmark_scored':False,
        'note':'New-to-model source holdout, not necessarily chronologically recent. CC BY-NC research restrictions apply.'}
    write_json(output/'sample_manifest.json',result)
    print(json.dumps(result,indent=2),flush=True)
    return result


def prepare_multisource_version(resource_root: str | Path, sample: dict) -> dict:
    root=Path(resource_root)
    parent_pointer=sample['parent_manifest']
    assert file_digest(Path(parent_pointer['manifest']))==parent_pointer['manifest_sha256']
    manifest=json.loads(Path(parent_pointer['manifest']).read_text(encoding='utf-8'))
    original_payload=manifest['payloads']['url']
    assert file_digest(Path(original_payload['path']))==original_payload['sha256']
    legacy=pd.read_parquet(original_payload['path'])
    # These source scores are already observed. Their new internal tests are diagnostic.
    legacy['partition']=legacy.group_id.map(fold_for_group)
    assert file_digest(Path(sample['sample_path']))==sample['sample_sha256']
    external=pd.read_parquet(sample['sample_path'])
    assert not set(legacy.domain)&set(external.domain)
    combined=pd.concat([legacy,external],ignore_index=True).sort_values('record_id').reset_index(drop=True)
    assert_group_disjoint(combined)
    assert combined.exact_hash.is_unique
    version='multisource_'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    processed,splits=root/'processed'/version,root/'splits'/version
    processed.mkdir(parents=True,exist_ok=False)
    splits.mkdir(parents=True,exist_ok=False)
    path=processed/'url.parquet'
    combined.to_parquet(path,index=False)
    split=splits/'url_splits.csv'
    combined[['record_id','source','source_file','source_row','group_id','exact_hash','partition','label']].to_csv(split,index=False)
    manifest['parent_manifest']=parent_pointer
    manifest['version']=version
    manifest['created_at_utc']=datetime.now(timezone.utc).isoformat()
    manifest['payloads']['url']={'path':str(path),'sha256':file_digest(path),'split_path':str(split),'split_sha256':file_digest(split)}
    manifest['task_summaries']['url']=_task_summary(combined)
    manifest['benchmark_sample']=sample
    manifest['partition_exposure']={'url':{'test':'Diagnostic holdout within previously performance-observed legacy sources; not new independent evaluation.',
        'external':'Previously unscored DeepURLBench author-source sample; canonical/domain-disjoint from all legacy development. Research/non-commercial only.'}}
    acquisition=sample['acquisition']
    manifest['source_reports'].append(dict(path=Path(acquisition['local_path']).relative_to(root).as_posix(),
        bytes=acquisition['actual_bytes'],sha256=acquisition['actual_sha256'],parsed=acquisition['rows'],
        accepted=len(external),rejected=0,labels=sample['raw_label_counts'],columns=acquisition['columns'],
        role='Research holdout; unselected raw records are sampling exclusions, not supervised-training rows.'))
    old_quarantine=Path(manifest['payloads']['quarantine']['path'])
    shutil.copy2(old_quarantine,processed/'quarantine.csv')
    manifest['payloads']['quarantine']={'path':str(processed/'quarantine.csv'),'sha256':file_digest(processed/'quarantine.csv')}
    manifest['split_policy']='Text tasks reuse immutable v1 payloads/splits. URL: all previously observed legacy sources become domain-hash 80/10/10 development/diagnostic data; fresh author-source sample remains external only.'
    destination=processed/'audit_manifest.json'
    write_json(destination,manifest)
    verified=verify_saved_version(root,version)
    pointer=dict(version=version,manifest=str(destination),manifest_sha256=file_digest(destination))
    write_json(root/'processed/LATEST.json',pointer)
    result={'pointer':pointer,'url_partitions':manifest['task_summaries']['url'],
            'partition_exposure':manifest['partition_exposure'],'verification':verified}
    write_json(processed/'verification.json',result)
    print(json.dumps(result,indent=2),flush=True)
    return result
