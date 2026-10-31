"""fastText language identification.

Runs either in the isolated Python 3.11 runtime (Windows development) or in-process where
fasttext is installed (Linux image). Reads UTF-8 JSON from stdin when run as a script.
"""
from functools import lru_cache
from pathlib import Path
import hashlib
import json
import sys


@lru_cache(maxsize=2)
def _load(path):
    import fasttext
    return fasttext.load_model(path)


def predict(model_path, texts):
    if not isinstance(texts,list) or not 1<=len(texts)<=100 or any(not isinstance(v,str) or not v.strip() or len(v)>100000 for v in texts):
        raise ValueError('Expected 1..100 nonempty strings, at most 100000 characters each')
    path=Path(model_path).resolve(strict=True)
    model=_load(str(path))
    results=[]
    for text in texts:
        # model.f.predict returns plain (probability, label) pairs. The public model.predict wrapper
        # builds a numpy array with copy=False, which fails on NumPy 2.
        pairs=model.f.predict(' '.join(text.split()),3,0.0,'strict')
        top=[{'language':label.removeprefix('__label__'),'score':float(score)} for score,label in pairs]
        # fastText returns nothing for text with no recognisable characters (digits or symbols only): that is
        # 'uncertain', not an error.
        second=top[1]['score'] if len(top)>1 else 0.0
        reliable=bool(top) and sum(c.isalpha() for c in text)>=20 and top[0]['score']>=.7 and top[0]['score']-second>=.2
        results.append({'status':'detected' if reliable else 'uncertain','language':top[0]['language'] if reliable else None,'candidates':top})
    with path.open('rb') as stream: sha=hashlib.file_digest(stream,'sha256').hexdigest()
    return {'component':'fasttext_lid176','model_sha256':sha,'probabilities_calibrated':False,
        'limits':'Generic language ID; short or code-mixed text may be wrong. A language result does not validate fraud classification.','predictions':results}


def main():
    sys.stdin.reconfigure(encoding='utf-8')
    sys.stdout.reconfigure(encoding='utf-8')
    request=json.load(sys.stdin)
    print(json.dumps(predict(request['model'],request['texts'])))


if __name__=='__main__': main()
