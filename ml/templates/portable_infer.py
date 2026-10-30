"""Run a trusted Satark classifier bundle with its recorded compatible Python packages.

Use --verify for fictional input smoke tests, or --input messages.json for a JSON
list of text/URL strings. Checksums detect accidental changes, not malicious
replacement of a bundle and its checksum index. Never load untrusted uploads.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import sys


def verify_files(folder):
    listed=set()
    for line in (folder/'checksums.sha256').read_text(encoding='utf-8').splitlines():
        expected,name=line.split('  ',1)
        if Path(name).name!=name or '/' in name or '\\' in name or name in ('.','..'):
            raise ValueError('Checksum index contains nonlocal filename')
        if name in listed or len(expected)!=64:
            raise ValueError('Invalid/duplicate checksum entry')
        path=folder/name
        if not path.is_file() or path.is_symlink():
            raise ValueError('Missing or linked payload: '+name)
        with path.open('rb') as stream:
            if hashlib.file_digest(stream,'sha256').hexdigest()!=expected.lower():
                raise ValueError('Integrity mismatch: '+name)
        listed.add(name)
    if not {'pipeline.joblib','runtime_src.zip','portable_infer.py','labels.json','status.json'}<=listed:
        raise ValueError('Incomplete portable bundle')
    if not json.loads((folder/'status.json').read_text(encoding='utf-8')).get('model_artifact_ready'):
        raise ValueError('Model export is unfinished')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',type=Path)
    parser.add_argument('--verify',action='store_true')
    args=parser.parse_args()
    folder=Path(__file__).resolve().parent
    verify_files(folder)
    labels=json.loads((folder/'labels.json').read_text(encoding='utf-8'))
    if args.verify:
        texts=['https://example.com/about','http://192.0.2.1/login'] if labels['task']=='url' else [
            'Fictional ordinary appointment reminder.', 'Fictional urgent account verification request.']
    elif args.input:
        texts=json.loads(args.input.read_text(encoding='utf-8'))
    else:
        parser.error('Use --verify or --input with a JSON list')
    if not isinstance(texts,list) or not 1<=len(texts)<=1000 or any(
            not isinstance(t,str) or not t.strip() or len(t)>500000 for t in texts):
        raise ValueError('Expected 1-1000 nonempty strings, at most 500000 characters each')
    sys.path.insert(0,str(folder/'runtime_src.zip'))
    import joblib
    import numpy as np
    from threadpoolctl import threadpool_limits
    model=joblib.load(folder/'pipeline.joblib')
    if list(model.classes_)!=labels['class_order']:
        raise ValueError('Serialized model and labels.json have different class order')
    thresholds=json.loads((folder/'thresholds.json').read_text(encoding='utf-8'))
    if model.positive_label!=thresholds['positive_label'] or abs(model.threshold-thresholds['threshold'])>1e-12:
        raise ValueError('Serialized model and thresholds.json disagree')
    with threadpool_limits(limits=4):
        probabilities=model.predict_proba(texts)
        predictions=model.predict(texts)
    if not np.isfinite(probabilities).all() or not np.allclose(probabilities.sum(1),1,atol=1e-6):
        raise ValueError('Invalid score output')
    result={'model_version':model.model_version,'scope':'research baseline; scores not claimed calibrated',
        'verified_portable_reload':True,'predictions':[{'label':str(label),
        'scores':{str(c):float(v) for c,v in zip(model.classes_,scores)}}
        for label,scores in zip(predictions,probabilities)]}
    print(json.dumps(result,indent=2,ensure_ascii=True))


if __name__=='__main__':main()
