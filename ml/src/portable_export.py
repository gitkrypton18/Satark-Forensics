"""Enrich evaluated bundles with pinned source and verify outside the repository."""
from __future__ import annotations
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile
from .bundles import verify_checksums
from .data_audit import file_digest


def make_portable(folder: str | Path, *, source_directory: str | Path | None=None) -> dict:
    folder=Path(folder).resolve(strict=True)
    verify_checksums(folder)
    source=Path(source_directory) if source_directory else Path(__file__).parent
    expected=json.loads((folder/'code_manifest.json').read_text(encoding='utf-8'))
    if any(Path(name).name!=name or not name.endswith('.py') for name in expected):
        raise ValueError('Unexpected runtime source filename')
    for name,sha in expected.items():
        if file_digest(source/name)!=sha:
            raise ValueError('Current source does not match trained model: '+name)
    archive=folder/'runtime_src.zip'
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr('src/__init__.py','"""Pinned Satark runtime package for this trusted model bundle."""\n')
        for name in sorted(expected):
            z.write(source/name,'src/'+name)
    template=Path(__file__).parent.parent/'templates/portable_infer.py'
    shutil.copy2(template,folder/'portable_infer.py')
    (folder/'PORTABLE_USAGE.md').write_text('''# Portable research inference\n\nUse the compatible Python/package versions in environment.txt. Only load trusted local bundles.\n\nRun `python portable_infer.py --verify` from this folder for fictional-input reload checks. Run `python portable_infer.py --input path/to/messages.json` for a JSON list of text/URL strings. No repository or notebook state is required; runtime_src.zip supplies the pinned custom classes.\n\nChecksums detect accidental modification, not an attacker replacing all files. Model scores are not calibrated fraud probabilities. Read model_card.md, source/label limits, partition exposure and quality review before integration. Missing optional pretrained weights/runtime dependencies remain separate requirements.\n''',encoding='utf-8')
    (folder/'checksums.sha256').write_text('\n'.join(file_digest(p)+'  '+p.name
        for p in sorted(folder.iterdir()) if p.is_file() and p.name!='checksums.sha256')+'\n',encoding='utf-8')
    verify_checksums(folder)
    env=os.environ.copy()
    env.pop('PYTHONPATH',None)
    with tempfile.TemporaryDirectory(prefix='satark_portable_verify_') as directory:
        process=subprocess.run([sys.executable,str(folder/'portable_infer.py'),'--verify'],
            cwd=directory,env=env,capture_output=True,text=True,timeout=120)
    if process.returncode:
        raise RuntimeError('Out-of-repository inference failed: '+process.stderr[-2500:])
    result=json.loads(process.stdout)
    if not result.get('verified_portable_reload'):
        raise ValueError('Missing portable reload evidence')
    report={'bundle':str(folder),'verified_outside_repository':True,'model_version':result['model_version'],
            'prediction_count':len(result['predictions']),'pinned_source_files':sorted(expected),
            'runtime_zip_sha256':file_digest(archive)}
    # Keep verification metadata outside the resealed bundle, preserving its checksum index.
    output=folder.parent/(folder.name+'_portable_verification.json')
    output.write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2),flush=True)
    return report
