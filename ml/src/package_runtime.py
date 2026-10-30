"""Package the byte-identical Python inference sources beside the selected models."""
from pathlib import Path
import json
import shutil
import subprocess
import sys
import os
import importlib.metadata
from .data_audit import file_digest


def package_runtime(root,repo,version='v002'):
    root=Path(root); repo=Path(repo)
    registry=root/'trained_models/deployment_selection.json'
    selected=json.loads(registry.read_text(encoding='utf-8'))
    destination=root/f'trained_models/pipeline_runtime_{version}'
    if destination.exists(): raise FileExistsError('Runtime package already exists; do not overwrite silently')
    source=repo/'ml/src'; target=destination/'src'; target.mkdir(parents=True)
    required={'__init__.py','pipeline.py','bundles.py','embedding_inference.py','media_inference.py','analyze_local.py','evidence_signals.py','language_id.py','language_id_worker.py'}
    for entry in list(selected['classifiers'].values())+list(selected['message_heads'].values()):
        required.update(json.loads((Path(entry['bundle'])/'code_manifest.json').read_text(encoding='utf-8')))
    # Runtime imports use these shared modules even when an individual pickle does not.
    required.update({'features.py','training.py','data_audit.py'})
    for name in required:
        if Path(name).name!=name: raise ValueError('Unsafe runtime source name')
        shutil.copy2(source/name,target/name)
        assert file_digest(source/name)==file_digest(target/name)
    packages=('numpy','pandas','scipy','scikit-learn','joblib','threadpoolctl','tldextract')
    (destination/'requirements-classifiers.txt').write_text('\n'.join(p+'=='+importlib.metadata.version(p) for p in packages)+'\n',encoding='utf-8')
    (destination/'requirements-media-and-embeddings.txt').write_text('\n'.join(p+'=='+importlib.metadata.version(p) for p in ('torch','transformers','tokenizers','safetensors','Pillow','PyMuPDF'))+'\n',encoding='utf-8')
    (destination/'README.md').write_text('''# Satark offline inference runtime\n\nRun with the recorded compatible Anaconda Python. From this folder, use `python -m src.pipeline --registry ../deployment_selection.json --input <demo-request.json>`. Models are loaded once into a cache when their pinned source matches; otherwise the trusted bundle is run with its own pinned portable source. No training, network fetch, database or backend service is started.\n\nSupported inputs are message/email/transcript text and URL strings. Message analysis also returns twelve-way intent and five binary social flags. Scores are not calibrated fraud probabilities; read model cards/quality reviews and demo actual results. OCR, speech, translation, fresh Gujarati validation and live-web features are not silently supplied by these classifiers.\n\n`src.embedding_inference.E5Encoder` provides local 384-dimensional normalized embeddings with query/passage prefixes for later similarity/retrieval integration. It is not a fraud classifier or campaign proof. PyTorch/Transformers and the separately downloaded E5 weights are required for that optional component.\n''',encoding='utf-8')
    with (destination/'README.md').open('a',encoding='utf-8') as stream:
        stream.write('\n## General file and evidence entry point\n\nUse `python -m src.analyze_local --resources <Resources path> --input <request.json>` for arbitrary supported inputs. Text requests use kind message/url/email/transcript and text. Local media requests use kind image/pdf/audio/email_file and path; optional ocr_languages, audio_language and translate_audio configure extraction. Image/PDF inputs run native Tesseract as needed; audio uses native FFmpeg plus locally downloaded Whisper-base. The native prefix and pretrained weights remain in Resources, not installed into base. See requirements-media-and-embeddings.txt and runtime/media_native/conda-meta.\n\nActual file extraction and classification were checked in notebooks 09 and 10; their fictional fixtures establish operation, not population accuracy. The general entry point adds source-offset indicator candidates and checksum-verified exact OpenPhish snapshot lookup. Snapshot freshness is unknown; missing feeds and no-match results never imply safety. This is the reusable inference layer; database jobs, backend/UI integration, calibrated risk fusion and investigation workflow remain separate product requirements.\n')
    demo=destination/'example_request.json'
    demo.write_text(json.dumps({'kind':'message','text':'Your library book is ready for collection tomorrow. No payment is needed.','include_heads':True}),encoding='utf-8')
    env=os.environ.copy(); env.pop('PYTHONPATH',None)
    process=subprocess.run([sys.executable,'-m','src.pipeline','--registry',str(registry),'--input',str(demo)],
        cwd=destination,env=env,capture_output=True,text=True,timeout=180)
    if process.returncode: raise RuntimeError('Standalone pipeline execution failed: '+process.stderr[-2000:])
    result=json.loads(process.stdout)
    assert result['kind']=='message' and 'intent' in result['components'] and len(result['components']['social_engineering'])==5
    (destination/'smoke_result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    metadata={'path':str(destination),'python':sys.version,'standalone_message_and_heads_passed':True,
        'sources':{name:file_digest(target/name) for name in sorted(required)},'registry_sha256':file_digest(registry)}
    (destination/'package_manifest.json').write_text(json.dumps(metadata,indent=2)+'\n',encoding='utf-8')
    (destination/'checksums.sha256').write_text('\n'.join(file_digest(p)+'  '+p.relative_to(destination).as_posix()
        for p in sorted(destination.rglob('*')) if p.is_file() and p.name!='checksums.sha256' and '__pycache__' not in p.parts)+'\n',encoding='utf-8')
    print(json.dumps(metadata,indent=2),flush=True)
    return metadata
