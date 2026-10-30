"""Integrity checks and Python inference for trusted, locally exported bundles."""
from __future__ import annotations
import argparse
import json
from pathlib import Path

import joblib
import numpy as np
from threadpoolctl import threadpool_limits
from .data_audit import file_digest

REQUIRED = {'pipeline.joblib','labels.json','thresholds.json','metrics.json','training_config.json',
            'data_manifest.json','environment.txt','model_card.md','code_manifest.json','status.json'}


def verify_checksums(folder: str | Path) -> dict:
    folder=Path(folder).resolve(strict=True)
    listed=set()
    for line in (folder/'checksums.sha256').read_text(encoding='utf-8').splitlines():
        expected,name=line.split('  ',1)
        if len(expected)!=64 or any(c not in '0123456789abcdefABCDEF' for c in expected):
            raise ValueError('Invalid checksum')
        if Path(name).name!=name or '/' in name or '\\' in name or name in ('.','..'):
            raise ValueError('Bundle checksum entries must be plain filenames')
        path=folder/name
        if not path.is_file() or path.is_symlink() or file_digest(path)!=expected.lower():
            raise ValueError('Bundle integrity mismatch: '+name)
        if name in listed:
            raise ValueError('Duplicate checksum entry')
        listed.add(name)
    if not REQUIRED<=listed:
        raise ValueError('Required payload absent from checksum index')
    status=json.loads((folder/'status.json').read_text(encoding='utf-8'))
    if not status.get('model_artifact_ready') or not status.get('reload_predictions_match'):
        raise ValueError('Bundle has not completed finalization')
    return {'verified_payloads':len(listed),'status':status,'folder':str(folder)}


def load_trusted_bundle(folder: str | Path):
    """Checksums detect accidental changes, not malicious replacement by an author."""
    folder=Path(folder).resolve(strict=True)
    verify_checksums(folder)
    return joblib.load(folder/'pipeline.joblib')


def predict(folder: str | Path, texts: list[str]) -> list[dict]:
    if not isinstance(texts,list) or not texts or len(texts)>1000:
        raise ValueError('Expected 1-1000 text/URL strings')
    if any(not isinstance(t,str) or not t.strip() or len(t)>500000 for t in texts):
        raise ValueError('Expected nonempty strings of at most 500000 characters')
    model=load_trusted_bundle(folder)
    with threadpool_limits(limits=4):
        probabilities=model.predict_proba(texts)
        predictions=model.predict(texts)
    if not np.isfinite(probabilities).all() or not np.allclose(probabilities.sum(axis=1),1,atol=1e-6):
        raise ValueError('Invalid model probability output')
    return [{'label':str(label),'scores':{str(c):float(p) for c,p in zip(model.classes_,row)},
             'model_version':model.model_version,'probabilities_calibrated':False}
            for label,row in zip(predictions,probabilities)]


def verify_bundle(folder: str | Path) -> dict:
    folder=Path(folder).resolve(strict=True)
    result=verify_checksums(folder)
    labels=json.loads((folder/'labels.json').read_text(encoding='utf-8'))
    inputs=['https://example.com/about','http://192.0.2.1/login?x=1'] if labels['task']=='url' else [
        'Fictional ordinary appointment reminder for tomorrow.',
        'Fictional test notice requesting an urgent account verification.',
        'આ એક કાલ્પનિક પરીક્ષણ સંદેશ છે.']
    outputs=predict(folder,inputs)
    if any(list(row['scores'])!=labels['class_order'] for row in outputs):
        raise ValueError('Serialized model and labels.json disagree on class order')
    model=load_trusted_bundle(folder)
    thresholds=json.loads((folder/'thresholds.json').read_text(encoding='utf-8'))
    if model.positive_label!=thresholds['positive_label'] or abs(model.threshold-thresholds['threshold'])>1e-12:
        raise ValueError('Serialized model and thresholds.json disagree')
    result.update(task=labels['task'],target=labels['target'],prediction_count=len(outputs),
                  finite_normalized_scores=True,model_version=outputs[0]['model_version'])
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle',required=True,type=Path)
    parser.add_argument('--input',type=Path,help='JSON list of text/URL strings; omit for integrity/inference smoke verification.')
    args=parser.parse_args()
    result=predict(args.bundle,json.loads(args.input.read_text(encoding='utf-8'))) if args.input else verify_bundle(args.bundle)
    print(json.dumps(result,indent=2,ensure_ascii=False))
