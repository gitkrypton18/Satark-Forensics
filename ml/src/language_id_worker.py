"""Isolated Python 3.11 fastText worker. Reads UTF-8 JSON from stdin."""
from pathlib import Path
import sys,json,hashlib


def main():
    sys.stdin.reconfigure(encoding='utf-8')
    sys.stdout.reconfigure(encoding='utf-8')
    import fasttext
    request=json.load(sys.stdin)
    texts=request['texts']
    if not isinstance(texts,list) or not 1<=len(texts)<=100 or any(not isinstance(v,str) or not v.strip() or len(v)>100000 for v in texts):
        raise ValueError('Expected 1..100 nonempty strings, at most 100000 characters each')
    path=Path(request['model']).resolve(strict=True)
    model=fasttext.load_model(str(path))
    labels,scores=model.predict([' '.join(t.split()) for t in texts],k=3)
    results=[]
    for text,names,values in zip(texts,labels,scores):
        top=[{'language':name.removeprefix('__label__'),'score':float(score)} for name,score in zip(names,values)]
        reliable=sum(c.isalpha() for c in text)>=20 and top[0]['score']>=.7 and top[0]['score']-top[1]['score']>=.2
        results.append({'status':'detected' if reliable else 'uncertain','language':top[0]['language'] if reliable else None,'candidates':top})
    with path.open('rb') as stream: sha=hashlib.file_digest(stream,'sha256').hexdigest()
    print(json.dumps({'component':'fasttext_lid176','model_sha256':sha,'probabilities_calibrated':False,
        'limits':'Generic language ID; short or code-mixed text may be wrong. A language result does not validate fraud classification.','predictions':results}))


if __name__=='__main__': main()
