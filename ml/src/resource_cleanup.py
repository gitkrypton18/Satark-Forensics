"""Conservative post-training layout cleanup with a complete relocation/deletion log."""
from pathlib import Path
from datetime import datetime,timezone
import csv
import json
import shutil
from .data_audit import file_digest
from .bundles import verify_checksums


def cleanup(root: str | Path) -> dict:
    root=Path(root).resolve(strict=True)
    registry_path=root/'trained_models/deployment_selection.json'
    registry=json.loads(registry_path.read_text(encoding='utf-8'))
    if len(registry.get('classifiers',{}))!=4 or len(registry.get('message_heads',{}))!=6:
        raise ValueError('Complete verified model selection required before cleanup')
    log_path=root/'manifests/cleanup_log.json'
    if log_path.exists(): raise FileExistsError('Cleanup already recorded; do not repeat mutations blindly')
    journal=root/'manifests/cleanup_in_progress.json'
    prior=json.loads(journal.read_text(encoding='utf-8')) if journal.exists() else {}
    mapping=prior.get('mapping',{}); moves=prior.get('moves',[]); deleted=prior.get('deleted',[]); retained=[]
    def checkpoint():
        journal.write_text(json.dumps({'mapping':mapping,'moves':moves,'deleted':deleted},indent=2)+'\n',encoding='utf-8')
    def checked(path):
        path=Path(path)
        resolved=path.resolve()
        if resolved==root or not resolved.is_relative_to(root): raise ValueError('Cleanup target outside resource root')
        if path.is_symlink(): raise ValueError('Refusing cleanup through a symlink')
        return path
    def move(source,destination):
        source=checked(source); destination=checked(destination)
        if not source.exists(): return
        if destination.exists(): raise FileExistsError('Destination already exists: '+str(destination))
        before={p.relative_to(source).as_posix():file_digest(p) for p in source.rglob('*') if p.is_file()}
        destination.parent.mkdir(parents=True,exist_ok=True)
        shutil.move(str(source),str(destination))
        assert all(file_digest(destination/name)==sha for name,sha in before.items())
        mapping[str(source)]=str(destination)
        moves.append({'from':str(source),'to':str(destination),'files_hash_verified':len(before)})
        checkpoint()
    for name in ('fonts','ocr'): move(root/name,root/'assets'/name)
    move(root/'checksums',root/'manifests/checksums')
    for target in registry['message_heads']:
        move(root/'trained_models'/('message_'+target),root/'trained_models/message/heads'/target)
    reviews=root/'trained_models/quality_reviews'
    for review_file in reviews.glob('*.json'):
        review=json.loads(review_file.read_text(encoding='utf-8'))
        if review.get('deployment_eligible') is False:
            source=root/'trained_models/url'/review_file.stem
            if source.exists(): move(source,root/'trained_models/archive/url'/review_file.stem)
    def relocate(value):
        if isinstance(value,dict): return {k:relocate(v) for k,v in value.items()}
        if isinstance(value,list): return [relocate(v) for v in value]
        if isinstance(value,str):
            for old,new in sorted(mapping.items(),key=lambda x:-len(x[0])):
                if value==old or value.startswith(old+'\\') or value.startswith(old+'/'): return new+value[len(old):]
        return value
    registry=relocate(registry)
    registry_path.write_text(json.dumps(registry,indent=2)+'\n',encoding='utf-8')
    for review_file in reviews.glob('*.json'):
        review_file.write_text(json.dumps(relocate(json.loads(review_file.read_text(encoding='utf-8'))),indent=2)+'\n',encoding='utf-8')
    # Relocate non-bundle verification sidecars only; never rewrite sealed model payloads.
    for path in (root/'trained_models').rglob('*_portable_verification.json'):
        path.write_text(json.dumps(relocate(json.loads(path.read_text(encoding='utf-8'))),indent=2)+'\n',encoding='utf-8')
    pointer=json.loads((root/'processed/LATEST.json').read_text(encoding='utf-8'))
    current=json.loads(Path(pointer['manifest']).read_text(encoding='utf-8'))
    old_version='robust_url_20261030T143446484015Z'
    referenced=[json.loads(p.read_text(encoding='utf-8')).get('manifest','') for p in (root/'trained_models').rglob('data_manifest.json')]
    old_manifest=root/'processed'/old_version/'audit_manifest.json'
    corrected_manifest=root/'processed/robust_url_20261030T144109218828Z/audit_manifest.json'
    canonical_version=json.loads(corrected_manifest.read_text(encoding='utf-8')) if corrected_manifest.exists() else current
    if old_manifest.exists() and not any(v and Path(v).resolve()==old_manifest.resolve() for v in referenced):
        old=json.loads(old_manifest.read_text(encoding='utf-8'))
        for key in ('path','split_path'):
            duplicate=checked(old['payloads']['url'][key]); canonical=checked(canonical_version['payloads']['url'][key])
            if duplicate.exists() and duplicate!=canonical and file_digest(duplicate)==file_digest(canonical):
                entry={'path':str(duplicate),'canonical_identical_file':str(canonical),'bytes':duplicate.stat().st_size,
                    'sha256':file_digest(duplicate),'reason':'Exact duplicate payload from superseded quarantine-defective version; no trained bundle references this version.'}
                duplicate.unlink(); deleted.append(entry); checkpoint()
        (old_manifest.parent/'CLEANUP_NOTICE.md').write_text('This superseded, quarantine-defective version is retained as a historical manifest only. Byte-identical URL data/splits were removed after verifying the corrected canonical copies. It is not an active/reproducible selected data version. See manifests/cleanup_log.json for hashes and surviving canonical paths.\n',encoding='utf-8')
    else: retained.append('Superseded data retained because a model references it or no historical manifest is present.')
    manifest=root/'manifests/resource_manifest.csv'
    with manifest.open(encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f); fields=reader.fieldnames; rows=list(reader)
    latest={}; additions=[]
    for row in rows:
        updated=dict(row); updated['local_path']=relocate(row['local_path'])
        if updated['local_path']!=row['local_path']:
            updated['notes']=row['notes']+'; relocated after model finalization, original source/hash retained'
            additions.append(updated)
        latest[updated['local_path']]=updated
    with manifest.open('a',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=fields); writer.writerows(list({r['local_path']:r for r in additions}.values()))
    with (root/'manifests/resource_manifest_latest.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=fields); writer.writeheader(); writer.writerows(latest.values())
    lines=['# Current resource manifest','','Generated from the append-only acquisition history after verified relocation. Model/runtime quality remains a separate check.','']
    for row in latest.values():
        lines.extend(['## '+row['resource'],'']+['- '+key+': '+str(row[key]) for key in fields if key!='resource']+[''])
    (root/'manifests/RESOURCE_MANIFEST.md').write_text('\n'.join(lines),encoding='utf-8')
    checksum_dir=root/'manifests/checksums'; checksum_dir.mkdir(exist_ok=True)
    index=checksum_dir/'sha256.txt'
    if index.exists() and not (checksum_dir/'sha256_before_restructure.txt').exists():
        shutil.copy2(index,checksum_dir/'sha256_before_restructure.txt')
    verified_files={}
    for row in latest.values():
        path=Path(row['local_path'])
        if path.is_file():
            sha=file_digest(path)
            if row['sha256'] and sha!=row['sha256'].lower(): raise ValueError('Resource checksum mismatch: '+str(path))
            verified_files[path.relative_to(root).as_posix()]=sha
    index.write_text('\n'.join(sha+'  '+name for name,sha in sorted(verified_files.items()))+'\n',encoding='utf-8')
    for entry in list(registry['classifiers'].values())+list(registry['message_heads'].values()): verify_checksums(entry['bundle'])
    result={'created_at_utc':datetime.now(timezone.utc).isoformat(),'root':str(root),'moves':moves,'deleted':deleted,
        'bytes_of_verified_duplicates_removed':sum(x['bytes'] for x in deleted),'retained_notes':retained,
        'resource_files_verified':len(verified_files),
        'unique_raw_sources_deleted':0,'selected_models_deleted':0,'selected_bundle_checksums_pass':True,
        'active_data_version_unchanged':pointer,'historical_model_payloads_rewritten':False}
    log_path.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    journal.unlink(missing_ok=True)
    (root/'README.md').write_text('''# Satark resources: start here\n\nUse these four folders for day-to-day work:\n\n- **datasets/**: original downloaded datasets. Preserve these for source/provenance checks.\n- **processed/** and **splits/**: cleaned, protected training/validation/test data. Use processed/LATEST.json, not a historical version.\n- **trained_models/**: our selected classifiers. deployment_selection.json is the pipeline entry point. Message intent/social heads live under message/heads/. Failed URL artifacts are under archive/.\n- **demo_testing/**: judge examples, expected labels and actual results; never use it to train.\n\nSupporting resources: models/ contains downloaded pretrained weights; assets/ contains OCR language packs and fonts; threat_intel/ and benchmarks/ retain their original source/evaluation material; runtime/ supplies the scoped notebook runtime; manifests/ contains source/license/checksum and cleanup records; experiments/ preserves CV, metrics and failed attempts. Models being present does not certify production accuracy. Missing access-gated/runtime components are recorded in the project docs and resource manifest.\n\nDo not delete files merely because they are not active training inputs: audit-only UCI/Hinglish sources and original benchmark records preserve attribution, leakage checks and reproducibility. Cleanup removed only verified identical superseded payload copies, with hashes and surviving paths in manifests/cleanup_log.json.\n''',encoding='utf-8')
    print(json.dumps(result,indent=2),flush=True)
    return result
