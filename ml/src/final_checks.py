"""Fresh-process bundle verification and an explicit research-baseline registry."""
from __future__ import annotations
import json
import os
from pathlib import Path
import subprocess
import sys
import hashlib
import tempfile
import zipfile
from .bundles import verify_checksums
from .data_audit import SOCIAL, file_digest
from .training import write_json


def discover_primary_bundles(resource_root: str | Path) -> dict[str,str]:
    root=Path(resource_root)
    pointer=json.loads((root/'processed/LATEST.json').read_text(encoding='utf-8'))
    current=json.loads(Path(pointer['manifest']).read_text(encoding='utf-8'))
    if file_digest(Path(pointer['manifest']))!=pointer['manifest_sha256']:
        raise ValueError('Current data manifest checksum mismatch')
    found={}
    for task in ('url','message','email','transcript'):
        candidates=[]
        for path in sorted((root/'trained_models'/task).glob('*/status.json')):
            folder=path.parent
            status=json.loads(path.read_text(encoding='utf-8'))
            if not status.get('model_artifact_ready'):
                continue
            review=root/'trained_models/quality_reviews'/(folder.name+'.json')
            if review.exists() and not json.loads(review.read_text(encoding='utf-8')).get('deployment_eligible',False):
                continue
            data=json.loads((folder/'data_manifest.json').read_text(encoding='utf-8'))
            trained_manifest=Path(data['manifest'])
            if file_digest(trained_manifest)!=data['manifest_sha256']:
                raise ValueError('Trained data manifest checksum mismatch')
            trained=json.loads(trained_manifest.read_text(encoding='utf-8'))
            # A URL-only data revision must not invalidate unchanged text payloads.
            if trained['payloads'][task]['sha256']==current['payloads'][task]['sha256']:
                candidates.append(folder)
        if not candidates:
            raise FileNotFoundError('No finalized current-data bundle for '+task)
        found[task]=str(candidates[-1])
    return found


def discover_all_bundles(resource_root: str | Path) -> dict[str,str]:
    root=Path(resource_root)
    found=discover_primary_bundles(root)
    message=json.loads((Path(found['message'])/'data_manifest.json').read_text(encoding='utf-8'))
    expected=json.loads(Path(message['manifest']).read_text(encoding='utf-8'))['payloads']['message']['sha256']
    for target in ('intent',)+tuple('social_'+name for name in SOCIAL):
        name='message_'+target
        candidates=[]
        status_files=list((root/'trained_models'/name).glob('*/status.json'))
        status_files+=list((root/'trained_models/message/heads'/target).glob('*/status.json'))
        for status_path in sorted(status_files):
            folder=status_path.parent
            review=root/'trained_models/quality_reviews'/(folder.name+'.json')
            if review.exists() and not json.loads(review.read_text()).get('deployment_eligible',False): continue
            status=json.loads(status_path.read_text())
            if not status.get('model_artifact_ready'): continue
            pointer=json.loads((folder/'data_manifest.json').read_text(encoding='utf-8'))
            path=Path(pointer['manifest'])
            if file_digest(path)!=pointer['manifest_sha256']: raise ValueError('Head data manifest changed')
            data=json.loads(path.read_text(encoding='utf-8'))
            if data['payloads']['message']['sha256']==expected: candidates.append(folder)
        if not candidates: raise FileNotFoundError('No evaluated matching bundle for '+name)
        found[name]=str(candidates[-1])
    return found


def verify_in_fresh_processes(repo_root: str | Path, bundles: dict[str,str]) -> dict:
    repo=Path(repo_root)
    results={}
    for task,folder in bundles.items():
        integrity=verify_checksums(folder)
        source=json.loads((Path(folder)/'code_manifest.json').read_text(encoding='utf-8'))
        portable=Path(folder)/'portable_infer.py'
        archive=Path(folder)/'runtime_src.zip'
        if portable.is_file() and archive.is_file():
            with zipfile.ZipFile(archive) as z:
                for name,expected in source.items():
                    if hashlib.sha256(z.read('src/'+name)).hexdigest()!=expected:
                        raise ValueError('Pinned runtime source does not match trained snapshot: '+name)
            env=os.environ.copy()
            env.pop('PYTHONPATH',None)
            with tempfile.TemporaryDirectory(prefix='satark_final_portable_') as directory:
                process=subprocess.run([sys.executable,str(portable),'--verify'],cwd=directory,
                                       env=env,capture_output=True,text=True,timeout=120)
        else:
            for name,expected in source.items():
                if file_digest(repo/'ml/src'/name)!=expected:
                    raise ValueError('Current inference source differs from trained snapshot: '+name)
            process=subprocess.run([sys.executable,'-m','src.bundles','--bundle',folder],
                                   cwd=repo/'ml',capture_output=True,text=True,timeout=120)
        if process.returncode:
            raise RuntimeError(task+' fresh-process inference failed: '+process.stderr[-2000:])
        verification=json.loads(process.stdout)
        labels=json.loads((Path(folder)/'labels.json').read_text(encoding='utf-8'))
        thresholds=json.loads((Path(folder)/'thresholds.json').read_text(encoding='utf-8'))
        report=json.loads((Path(folder)/'metrics.json').read_text(encoding='utf-8'))
        if not report.get('reload_predictions_match'):
            raise ValueError('Missing prediction-reload evidence')
        results[task]={'bundle':folder,'verification':verification,'labels':labels,'thresholds':thresholds,
            'final_metrics':{p:{k:r[k] for k in ('records','accuracy','macro_f1','false_positive_rate','pr_auc_average_precision') if k in r}
                             for p,r in report['final_holdouts'].items()},
            'limitations':['Research baseline; independent natural Gujarati/media/campaign validation remains missing.',
                           'Classifier probabilities are not claimed calibrated; spam is not confirmed financial fraud.']}
        print(json.dumps({task:results[task]},indent=2),flush=True)
    return results


def write_selection(resource_root: str | Path, results: dict) -> Path:
    primary={'url','message','email','transcript'}
    heads={'message_intent'}|{'message_social_'+name for name in SOCIAL}
    if set(results)!=primary|heads:
        raise ValueError('Four primary classifiers and all six message heads must be verified')
    root=Path(resource_root)
    path=root/'trained_models/deployment_selection.json'
    value={'state':'verified_research_baselines','production_quality_claim':False,
           'classifiers':{name:results[name] for name in sorted(primary)},
           'message_heads':{name[len('message_'):]:results[name] for name in sorted(heads)},'pretrained_components':{
               'e5':'Offline load tested; feature comparison recorded separately.',
               'fasttext':'Weights downloaded; Python runtime missing at environment checkpoint.',
               'ocr':'Language packs downloaded; engine/wrapper missing at environment checkpoint.',
               'indicbert_asr_translation':'Access-gated weights unavailable; not finalized by classifier exports.'}}
    write_json(path,value)
    print('Saved explicit baseline selection:',path,flush=True)
    return path


def plot_confusion_matrices(bundles: dict[str,str], output: str | Path) -> list[str]:
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    output=Path(output)
    output.mkdir(parents=True,exist_ok=True)
    paths=[]
    for task,folder in bundles.items():
        report=json.loads((Path(folder)/'metrics.json').read_text(encoding='utf-8'))
        partitions=[(p,r) for p,r in report['final_holdouts'].items() if 'confusion_matrix' in r]
        class_count=max(len(r['class_order']) for _,r in partitions)
        panel_width=max(6,class_count*.95)
        fig,axes=plt.subplots(1,len(partitions),figsize=(panel_width*len(partitions),max(5,class_count*.9)),squeeze=False)
        for axis,(partition,result) in zip(axes[0],partitions):
            matrix=np.asarray(result['confusion_matrix'])
            axis.imshow(matrix,cmap='Blues')
            classes=result['class_order']
            axis.set_xticks(range(len(classes)),classes,rotation=45,ha='right',fontsize=9 if len(classes)>6 else 11)
            axis.set_yticks(range(len(classes)),classes,fontsize=9 if len(classes)>6 else 11)
            axis.set_xlabel('Predicted')
            axis.set_ylabel('Source label')
            axis.set_title(f'{task}: {partition}\nn={result["records"]:,}, macro-F1={result["macro_f1"]:.3f}')
            cutoff=matrix.max()/2 if matrix.size else 0
            for (i,j),value in np.ndenumerate(matrix):
                axis.text(j,i,f'{value:,}',ha='center',va='center',color='white' if value>cutoff else 'black',fontsize=8 if len(classes)>6 else 11)
        fig.tight_layout()
        path=output/(task+'_confusion.png')
        fig.savefig(path,dpi=160)
        plt.close(fig)
        paths.append(str(path))
    return paths
