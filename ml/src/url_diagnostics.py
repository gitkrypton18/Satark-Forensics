"""Post-test diagnostics: these holdouts are now observed and cannot stay 'untouched'."""
from __future__ import annotations
import json
from pathlib import Path
import pandas as pd
from .training import write_json


def diagnose(resource_root: str | Path, bundle: str | Path) -> dict:
    root,folder=Path(resource_root),Path(bundle)
    pointer=json.loads((folder/'data_manifest.json').read_text(encoding='utf-8'))
    manifest=json.loads(Path(pointer['manifest']).read_text(encoding='utf-8'))
    frame=pd.read_parquet(manifest['payloads']['url']['path'])
    rows=[]
    for (source,label),part in frame.groupby(['source','label']):
        rows.append(dict(source=source,label=label,rows=len(part),
            explicit_scheme_fraction=float(part.text.str.contains('://',regex=False).mean()),
            https_fraction=float(part.text.str.startswith('https://').mean()),
            median_raw_length=float(part.text.str.len().median())))
    metrics=json.loads((folder/'metrics.json').read_text(encoding='utf-8'))
    result={'model_version':folder.name,'deployment_eligible':False,
        'reason':'Severe external source generalization failure. Preserve baseline as rejected research artifact.',
        'internal_macro_f1':metrics['final_holdouts']['test']['macro_f1'],
        'external_macro_f1':metrics['final_holdouts']['external']['macro_f1'],
        'external_accuracy':metrics['final_holdouts']['external']['accuracy'],
        'external_class_report':metrics['final_holdouts']['external']['classification_report'],
        'input_format_diagnostics':rows,
        'holdout_status':'Version-1 external performance has been observed. Subsequent use is diagnostic/development evidence, not a fresh untouched test.',
        'next_action':'Diagnose source/format bias; build a representative multisource development version and seek a fresh independently sourced holdout. Do not select on the same test and call it untouched.'}
    output=root/'trained_models/quality_reviews'
    output.mkdir(parents=True,exist_ok=True)
    write_json(output/(folder.name+'.json'),result)
    print(json.dumps(result,indent=2),flush=True)
    return result


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',default=r'F:\HACKHATHONS\Resources')
    p.add_argument('--bundle',required=True)
    a=p.parse_args()
    diagnose(a.root,a.bundle)
