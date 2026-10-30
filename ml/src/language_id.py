"""Call the isolated compatible language runtime without changing Anaconda base."""
from pathlib import Path
import subprocess,json,os


def detect_languages(root,texts):
    if not isinstance(texts,list) or not 1<=len(texts)<=100 or any(not isinstance(v,str) or not v.strip() or len(v)>100000 for v in texts):
        raise ValueError('Expected 1..100 nonempty strings of at most 100000 characters')
    root=Path(root); prefix=root/'runtime/language_id_py311'; executable=prefix/'python.exe'
    model=root/'models/language_id/lid.176.ftz'
    if not executable.is_file() or not model.is_file():
        return {'component':'fasttext_lid176','status':'unavailable','reason':'Compatible runtime or weights missing','predictions':[]}
    env=os.environ.copy();env.pop('PYTHONPATH',None)
    env['PATH']=os.pathsep.join([str(prefix),str(prefix/'Library/bin'),str(prefix/'Scripts'),env.get('PATH','')])
    process=subprocess.run([str(executable),str(Path(__file__).with_name('language_id_worker.py'))],
        input=json.dumps({'model':str(model),'texts':texts},ensure_ascii=False),env=env,
        capture_output=True,text=True,encoding='utf-8',timeout=45,
        creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if process.returncode: raise RuntimeError('Language runtime failed: '+process.stderr[-1500:])
    result=json.loads(process.stdout)
    if len(result['predictions'])!=len(texts): raise ValueError('Wrong language prediction count')
    return result
