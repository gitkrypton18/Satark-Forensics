"""Validation-only synthetic HTTP/HTTPS robustness diagnostic.

Changing protocol does not verify actual alternative website content. This tests
classification sensitivity only and must not be reported as real-world accuracy.
"""
from __future__ import annotations
import json
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import joblib
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits
from .data_audit import canonical_url, file_digest
from .training import write_json


def protocol_variant(value: str) -> str:
    parsed=urlsplit(canonical_url(value))
    return urlunsplit(('http' if parsed.scheme=='https' else 'https',parsed.netloc,
                       parsed.path,parsed.query,parsed.fragment))


def run_protocol_stress(resource_root: str | Path, experiment: str | Path, *, per_class: int=1000) -> dict:
    root,experiment=Path(resource_root),Path(experiment)
    config=json.loads((experiment/'run_config.json').read_text(encoding='utf-8'))
    if config['task']!='url':
        raise ValueError('URL experiment required')
    manifest_path=root/'processed'/config['dataset_version']/'audit_manifest.json'
    assert file_digest(manifest_path)==config['dataset_manifest_sha256']
    for name,expected in config['code_snapshot'].items():
        assert file_digest(Path(__file__).parent/name)==expected
    manifest=json.loads(manifest_path.read_text(encoding='utf-8'))
    payload=manifest['payloads']['url']
    assert file_digest(Path(payload['path']))==payload['sha256']
    data=pd.read_parquet(payload['path'])
    validation=data[data.partition=='val']
    sample=pd.concat([part.sample(n=min(len(part),per_class),random_state=42)
                      for _,part in validation.groupby('label')],ignore_index=True)
    model=joblib.load(experiment/'development_pipeline.joblib')
    changed=sample.text.map(protocol_variant).tolist()
    with threadpool_limits(limits=4):
        original=model.predict(sample.text.tolist())
        synthetic=model.predict(changed)
        original_scores=model.predict_proba(sample.text.tolist())
        synthetic_scores=model.predict_proba(changed)
    summaries={}
    for (source,label),part in sample.groupby(['source','label'],observed=True):
        mask=sample.index.isin(part.index)
        summaries[str(source)+' / '+str(label)]={'records':int(mask.sum()),'prediction_flip_fraction':float(np.mean(original[mask]!=synthetic[mask])),
            'original_predicted_phishing_fraction':float(np.mean(original[mask]=='phishing')),
            'variant_predicted_phishing_fraction':float(np.mean(synthetic[mask]=='phishing'))}
    result={'run_id':config['run_id'],'scope':'synthetic robustness on validation only, not real-world counterfactual accuracy',
        'records':len(sample),'samples_per_class_cap':per_class,'final_test_used':False,
        'overall_flip_fraction':float(np.mean(original!=synthetic)),
        'mean_absolute_score_change':float(np.mean(np.abs(original_scores-synthetic_scores))),
        'by_source_label':summaries,
        'limitations':'Protocol changes may alter actual website content/security; no alternate URL was fetched or relabelled as verified ground truth.'}
    write_json(experiment/'validation_protocol_stress.json',result)
    print(json.dumps(result,indent=2),flush=True)
    return result


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',default=r'F:\HACKHATHONS\Resources')
    p.add_argument('--experiment',required=True)
    a=p.parse_args()
    run_protocol_stress(a.root,a.experiment)
