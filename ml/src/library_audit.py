"""Check base-environment imports without installing/upgrading shared packages."""
from __future__ import annotations
import importlib.metadata
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


def audit_libraries(resource_root: str | Path) -> dict:
    names = ['numpy', 'pandas', 'scipy', 'sklearn', 'joblib', 'matplotlib', 'seaborn',
             'nbformat', 'nbclient', 'ipykernel', 'tldextract', 'xgboost', 'psutil',
             'PIL', 'safetensors', 'sentencepiece', 'pytesseract', 'fasttext',
             'sentence_transformers', 'onnxruntime']
    result = {'checked_at_utc': datetime.now(timezone.utc).isoformat(),
              'interpreter': sys.executable, 'prefix': sys.prefix, 'imports': {}}
    for name in names:
        try:
            proc = subprocess.run([sys.executable, '-c', f'import {name}; print("IMPORT_OK")'],
                                  capture_output=True, text=True, timeout=60)
            result['imports'][name] = {'passed': proc.returncode == 0,
                                      'returncode': proc.returncode,
                                      'diagnostic': (proc.stderr or proc.stdout)[-2500:]}
        except subprocess.TimeoutExpired:
            result['imports'][name] = {'passed': False, 'diagnostic': 'Import exceeded 60-second timeout.'}
    check = subprocess.run([sys.executable, '-m', 'pip', 'check'], capture_output=True,
                           text=True, timeout=60)
    result['pip_check'] = {'returncode': check.returncode,
                           'output': check.stdout, 'warnings': check.stderr}
    result['policy'] = 'No shared-package changes performed. Scope fixes to a verified blocker before altering base.'
    directory = Path(resource_root)/'experiments/environment'
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / ('libraries_' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ') + '.json')
    path.write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps({'report_path': str(path),
                      'passed_imports': [n for n,v in result['imports'].items() if v['passed']],
                      'failed_imports': {n:v for n,v in result['imports'].items() if not v['passed']},
                      'pip_check': result['pip_check']}, indent=2), flush=True)
    return result


if __name__ == '__main__':
    audit_libraries(Path(r'F:\HACKHATHONS\Resources'))
