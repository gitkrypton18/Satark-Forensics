"""Offline research inference orchestration; no HTTP service or backend integration."""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from contextvars import ContextVar
import joblib
import numpy as np
from threadpoolctl import threadpool_limits
from .bundles import verify_checksums
from .data_audit import SOCIAL, canonical_url, file_digest

PRIMARY={'message','url','email','transcript'}
HEADS={'intent'}|{'social_'+name for name in SOCIAL}


def locate_bundle(root: Path, recorded: str) -> Path:
    """The registry records absolute paths from the machine that trained the models (for example a
    Windows drive). Resolve each bundle relative to this registry's own folder instead, so the same
    registry works on any host or mount point."""
    parts=re.split(r'[\\/]+',str(recorded))
    names=[part.lower() for part in parts]
    marker=root.name.lower()
    if marker in names:
        index=len(names)-1-names[::-1].index(marker)
        return root.joinpath(*parts[index+1:])
    return Path(recorded)


def labels_from_scores(model,probabilities):
    classes=np.asarray(model.classes_)
    if len(classes)==2 and model.positive_label is not None:
        positive=list(classes).index(model.positive_label)
        return np.where(probabilities[:,positive]>=model.threshold,classes[positive],classes[1-positive])
    return classes[probabilities.argmax(axis=1)]


def validate_request(request: dict) -> dict:
    if not isinstance(request,dict): raise ValueError('Request must be an object')
    kind=request.get('kind')
    if kind not in PRIMARY: raise ValueError('kind must be message, url, email or transcript')
    text=request.get('text')
    if not isinstance(text,str) or not text.strip() or len(text)>500000:
        raise ValueError('text must be nonempty and at most 500000 characters')
    supplied=request.get('urls',[])
    if not isinstance(supplied,list) or len(supplied)>100 or any(not isinstance(v,str) for v in supplied):
        raise ValueError('urls must contain at most 100 URL strings')
    if not isinstance(request.get('include_heads',True),bool): raise ValueError('include_heads must be boolean')
    found=[text] if kind=='url' else [value.rstrip('.,;)]}') for value in re.findall(r'https?://[^\s<>"\u201c\u201d]+',text)]
    urls=[canonical_url(v) for v in supplied]
    invalid_extracted=0
    for value in found:
        try: urls.append(canonical_url(value))
        except (ValueError,UnicodeError):
            if kind=='url': raise
            invalid_extracted+=1
    urls=list(dict.fromkeys(urls))
    if len(urls)>100: raise ValueError('At most 100 distinct URLs per request')
    return {'kind':kind,'text':text,'urls':urls,'include_heads':request.get('include_heads',True),
            'invalid_extracted_urls':invalid_extracted}


class PortableExecutor:
    """Separate pinned runtimes prevent class/source collisions between model versions."""
    def __init__(self,registry: str | Path):
        self.path=Path(registry).resolve(strict=True)
        self.registry=json.loads(self.path.read_text(encoding='utf-8'))
        if self.registry.get('production_quality_claim') is not False:
            raise ValueError('Expected an explicitly scoped research-model registry')
        self.entries=dict(self.registry.get('classifiers',{}))
        self.entries.update({'message_'+key:value for key,value in self.registry.get('message_heads',{}).items()})
        if not PRIMARY<=set(self.entries): raise ValueError('Four verified primary classifiers required')
        self.root=self.path.parent
        self.entries={name:{**entry,'bundle':str(locate_bundle(self.root,entry['bundle']))} for name,entry in self.entries.items()}
        for name,entry in self.entries.items():
            folder=Path(entry['bundle']).resolve(strict=True)
            if not folder.is_relative_to(self.root.resolve()): raise ValueError('Model is outside trusted model root')
            review=self.root/'quality_reviews'/(folder.name+'.json')
            if review.exists() and not json.loads(review.read_text(encoding='utf-8')).get('deployment_eligible',False):
                raise ValueError('Quality-rejected bundle cannot be selected: '+name)
            verify_checksums(folder)
            labels=json.loads((folder/'labels.json').read_text(encoding='utf-8'))
            expected_task='message' if name.startswith('message_') else name
            expected_target=name[len('message_'):] if name.startswith('message_') else 'label'
            if labels['task']!=expected_task or labels['target']!=expected_target:
                raise ValueError('Registry task/target does not match model: '+name)
            if not (folder/'portable_infer.py').is_file() or not (folder/'runtime_src.zip').is_file():
                raise ValueError('Pinned portable runtime missing: '+name)

    def __call__(self,name: str,texts: list[str]) -> dict:
        if name not in self.entries: raise ValueError('Requested classifier is unavailable: '+name)
        folder=Path(self.entries[name]['bundle']).resolve(strict=True)
        review=self.root/'quality_reviews'/(folder.name+'.json')
        if review.exists() and not json.loads(review.read_text(encoding='utf-8')).get('deployment_eligible',False):
            raise ValueError('Quality-rejected model: '+name)
        verify_checksums(folder)
        env=os.environ.copy(); env.pop('PYTHONPATH',None)
        with tempfile.TemporaryDirectory(prefix='satark_inference_') as directory:
            data=Path(directory)/'input.json'
            data.write_text(json.dumps(texts,ensure_ascii=False),encoding='utf-8')
            process=subprocess.run([sys.executable,str(folder/'portable_infer.py'),'--input',str(data)],
                cwd=directory,env=env,capture_output=True,text=True,timeout=180)
        if process.returncode: raise RuntimeError('Classifier execution failed: '+name+' '+process.stderr[-1500:])
        result=json.loads(process.stdout)
        if len(result['predictions'])!=len(texts): raise ValueError('Wrong prediction count')
        return result


class CachedExecutor(PortableExecutor):
    """Load matching trusted runtimes once; fall back to pinned portable processes."""
    def __init__(self,registry):
        super().__init__(registry)
        self.models={}
        self.preprocessors={}
        self.feature_fingerprints={}
        self._request_features=ContextVar('satark_request_features',default=None)
        for name,entry in self.entries.items():
            folder=Path(entry['bundle'])
            source=json.loads((folder/'code_manifest.json').read_text(encoding='utf-8'))
            if all((Path(__file__).parent/file).is_file() and file_digest(Path(__file__).parent/file)==sha
                   for file,sha in source.items()):
                model=joblib.load(folder/'pipeline.joblib')
                labels=json.loads((folder/'labels.json').read_text(encoding='utf-8'))
                thresholds=json.loads((folder/'thresholds.json').read_text(encoding='utf-8'))
                if list(model.classes_)!=labels['class_order'] or model.positive_label!=thresholds['positive_label'] or abs(model.threshold-thresholds['threshold'])>1e-12:
                    raise ValueError('Serialized class order or threshold mismatch: '+name)
                self.models[name]=model
                preprocessing=model.pipeline[:-1]
                self.preprocessors[name]=preprocessing
                self.feature_fingerprints[name]=joblib.hash(preprocessing,hash_name='sha1')

    @contextmanager
    def request_scope(self):
        token=self._request_features.set({})
        try: yield
        finally: self._request_features.reset(token)

    def __call__(self,name,texts):
        if name not in self.models: return super().__call__(name,texts)
        folder=Path(self.entries[name]['bundle'])
        review=self.root/'quality_reviews'/(folder.name+'.json')
        if review.exists() and not json.loads(review.read_text(encoding='utf-8')).get('deployment_eligible',False):
            raise ValueError('Quality-rejected model: '+name)
        model=self.models[name]
        if not isinstance(texts,list) or not 1<=len(texts)<=1000 or any(not isinstance(text,str) or not text.strip() or len(text)>500000 for text in texts):
            raise ValueError('Expected 1..1000 nonempty text strings, at most 500000 characters each')
        with threadpool_limits(limits=4):
            cache=self._request_features.get()
            key=(self.feature_fingerprints[name],tuple(texts))
            matrix=cache.get(key) if cache is not None else None
            if matrix is None:
                matrix=self.preprocessors[name].transform(texts)
                if cache is not None: cache[key]=matrix
            probabilities=model.pipeline.steps[-1][1].predict_proba(matrix)
            predictions=labels_from_scores(model,probabilities)
        if not np.isfinite(probabilities).all() or not np.allclose(probabilities.sum(1),1,atol=1e-6):
            raise ValueError('Invalid classifier scores')
        return {'model_version':model.model_version,'scope':'Research baseline; scores not calibrated',
            'predictions':[{'label':str(label),'scores':{str(c):float(v) for c,v in zip(model.classes_,row)}}
                           for label,row in zip(predictions,probabilities)]}


def _analyze(request: dict,execute) -> dict:
    item=validate_request(request)
    kind=item['kind']
    output={'schema_version':'1.0','kind':kind,'scope':'research assistance; human review required',
        'probabilities_calibrated':False,'network_lookups_performed':False,'components':{},
        'review_required':False,'warnings':['Source labels and research test performance do not establish guilt or verified financial fraud.']}
    if item['invalid_extracted_urls']:
        output['review_required']=True
        output['warnings'].append(f"{item['invalid_extracted_urls']} malformed embedded URL(s) were not scored; review the original text.")
    if kind!='url':
        component=execute(kind,[item['text']])
        output['components'][kind]=component
        label=component['predictions'][0]['label']
        output['review_required']|=label in ('scam','spam','unwanted')
        if kind=='email': output['warnings'].append('Email unwanted means source-labelled spam/phishing mixture, not a pure financial-fraud diagnosis.')
        if kind=='transcript': output['warnings'].append('Transcript model has only 638 deduplicated records and very small benign test support; this accepts text, not audio.')
        if re.search('[\u0a80-\u0aff]',item['text']):
            output['warnings'].append('Gujarati independent validation is missing; treat classifier output as unvalidated for this language.')
            output['review_required']=True
        if kind=='message' and item['include_heads']:
            output['components']['intent']=execute('message_intent',[item['text']])
            output['components']['social_engineering']={name:execute('message_social_'+name,[item['text']]) for name in SOCIAL}
            output['warnings'].append('Fine-grained intents and social flags are source-labelled research outputs; rare intents and financial-pressure detection need additional labelled examples.')
    if item['urls']:
        urls=execute('url',item['urls'])
        output['components']['urls']={'count':len(item['urls']),**urls}
        output['review_required']|=any(p['label']=='phishing' for p in urls['predictions'])
        output['warnings'].append('URL model uses lexical strings only; no page, DNS, TLS or current feed verification was performed.')
        output['warnings'].append('URL labels cover benign versus phishing; malware and defacement are not separate trained classes.')
    return output


def analyze(request: dict,execute) -> dict:
    if hasattr(execute,'request_scope'):
        with execute.request_scope(): return _analyze(request,execute)
    return _analyze(request,execute)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--registry',type=Path,required=True)
    parser.add_argument('--input',type=Path,required=True,help='JSON object with kind, text, optional urls/include_heads')
    parser.add_argument('--portable',action='store_true',help='Use isolated pinned subprocesses instead of caching compatible trusted models')
    args=parser.parse_args()
    request=json.loads(args.input.read_text(encoding='utf-8'))
    validate_request(request)
    result=analyze(request,(PortableExecutor if args.portable else CachedExecutor)(args.registry))
    print(json.dumps(result,indent=2,ensure_ascii=True))
