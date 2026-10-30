"""Read-only resource checks; generated reports stay outside the application repo."""
from __future__ import annotations

import importlib.metadata
import importlib.util
import json
import platform
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path


def inspect_environment(resource_root: str | Path, *, check_encoder: bool = True) -> dict:
    root = Path(resource_root).resolve(strict=True)
    distributions = ('numpy', 'pandas', 'scikit-learn', 'scipy', 'joblib', 'nbformat',
                     'nbclient', 'torch', 'transformers', 'sentence-transformers',
                     'tldextract', 'xgboost', 'fasttext')
    packages = {}
    for name in distributions:
        try:
            packages[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            packages[name] = None
    datasets = []
    for path in sorted((root / 'datasets').rglob('*')):
        if path.is_file() and (path.suffix.lower() in ('.csv', '.json', '.jsonl')
                               or path.name == 'SMSSpamCollection'):
            datasets.append({'path': str(path.relative_to(root)), 'bytes': path.stat().st_size})
    result = {'checked_at_utc': datetime.now(timezone.utc).isoformat(),
              'resource_root': str(root), 'python': sys.version, 'interpreter': sys.executable,
              'platform': platform.platform(), 'packages': packages, 'data_files': datasets,
              'disk_free_bytes': shutil.disk_usage(root).free,
              'tesseract_on_path': shutil.which('tesseract'),
              'encoder_check': {'status': 'not_requested'}}
    if importlib.util.find_spec('psutil'):
        import psutil
        result['memory'] = {'total_bytes': psutil.virtual_memory().total,
                            'available_bytes': psutil.virtual_memory().available}
    import numpy as np
    import pandas as pd
    import joblib
    import sklearn
    import scipy
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    smoke = make_pipeline(TfidfVectorizer(), LogisticRegression(random_state=42))
    smoke.fit(['ordinary greetings', 'friendly greetings', 'fictional suspicious request',
               'suspicious request example'], [0, 0, 1, 1])
    result['classical_runtime_smoke'] = {'status': 'passed',
        'purpose': 'Library functionality check only; not a Satark trained model or evaluation.',
        'prediction_shape': list(smoke.predict_proba(['greetings']).shape)}
    import torch
    result['torch'] = {'version': torch.__version__, 'cuda_available': torch.cuda.is_available(),
                       'threads': torch.get_num_threads()}
    if check_encoder:
        try:
            from transformers import AutoModel, AutoTokenizer
            model_path = root / 'models/embeddings/multilingual-e5-small'
            torch.set_num_threads(min(4, torch.get_num_threads()))
            tokenizer = AutoTokenizer.from_pretrained(str(model_path), local_files_only=True,
                                                       trust_remote_code=False)
            model = AutoModel.from_pretrained(str(model_path), local_files_only=True,
                                              trust_remote_code=False).eval()
            batch = tokenizer(['query: ordinary message', 'query: सामान्य संदेश'],
                              padding=True, truncation=True, max_length=128, return_tensors='pt')
            with torch.inference_mode():
                hidden = model(**batch).last_hidden_state
                mask = batch['attention_mask'].unsqueeze(-1)
                pooled = (hidden * mask).sum(1) / mask.sum(1)
                vectors = torch.nn.functional.normalize(pooled, p=2, dim=1)
            assert tuple(vectors.shape) == (2, 384) and bool(torch.isfinite(vectors).all())
            result['encoder_check'] = {'status': 'passed', 'offline': True,
                'shape': list(vectors.shape), 'norms': vectors.norm(dim=1).tolist(),
                'note': 'Load/shape smoke test only; not language or fraud performance validation.'}
        except Exception as exc:
            result['encoder_check'] = {'status': 'failed', 'error_type': type(exc).__name__,
                                       'error': str(exc)[:1500], 'offline': True}
    result['limitations'] = ['No classifier training or dataset split has been performed by this check.',
        'fastText and OCR runtime availability require separate checks even when resource files exist.',
        'ScamShield split_group includes whole-source tags; derive duplicate/template groups before CV.']
    return result


def write_report(report: dict) -> Path:
    root = Path(report['resource_root'])
    output = root / 'experiments' / 'environment'
    output.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    path = output / f'environment_{stamp}.json'
    with path.open('x', encoding='utf-8') as stream:
        json.dump(report, stream, indent=2, ensure_ascii=False)
    return path


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--resource-root', default=r'F:\HACKHATHONS\Resources')
    parser.add_argument('--skip-encoder', action='store_true')
    args = parser.parse_args()
    report = inspect_environment(args.resource_root, check_encoder=not args.skip_encoder)
    output = write_report(report)
    print(json.dumps({'report_path': str(output), 'data_file_count': len(report['data_files']),
                      'classical_runtime_smoke': report['classical_runtime_smoke'],
                      'torch': report['torch'], 'encoder_check': report['encoder_check']}, indent=2))
