"""Synchronize a verified benchmark acquisition into generated resource manifests."""
from __future__ import annotations
import csv
import json
from pathlib import Path


def current_rows(root,rows):
    log=Path(root)/'manifests/cleanup_log.json'
    moves=json.loads(log.read_text(encoding='utf-8')).get('moves',[]) if log.exists() else []
    result={}
    for original in rows:
        row=dict(original)
        for move in moves:
            old,new=move['from'],move['to']
            if row['local_path']==old or row['local_path'].startswith(old+'\\'):
                row['local_path']=new+row['local_path'][len(old):]
        result[row['local_path']]=row
    return list(result.values())


def sync_benchmark(resource_root: str | Path):
    root=Path(resource_root)
    acquisition=json.loads((root/'benchmarks/deepurlbench/acquisition.json').read_text(encoding='utf-8'))
    if acquisition['status']!='downloaded_publisher_hash_verified':
        raise ValueError('Acquisition has not passed publisher hash verification')
    manifest=root/'manifests/resource_manifest.csv'
    with manifest.open(encoding='utf-8-sig',newline='') as stream:
        reader=csv.DictReader(stream)
        fields=reader.fieldnames
        rows=list(reader)
    row=dict(resource='DeepURLBench author dataset (without DNS)',category='research_benchmark',
        source_url=acquisition['file_url'],license_or_usage=acquisition['license'],
        local_path=acquisition['local_path'],status=acquisition['status'],bytes=acquisition['actual_bytes'],
        sha256=acquisition['actual_sha256'],
        notes='Author LFS SHA-256 verified. 22,192,924 source rows, labels benign/phishing/malware. Research/non-commercial restrictions. Selected benchmark excludes malware and legacy-domain overlap; see acquisition/sample manifests. Not used for model training.')
    if not any(r['local_path']==row['local_path'] and r['sha256'].lower()==row['sha256'] for r in rows):
        with manifest.open('a',encoding='utf-8',newline='') as stream:
            writer=csv.DictWriter(stream,fieldnames=fields)
            writer.writerow(row)
        rows.append(row)
    latest=current_rows(root,rows)
    with (root/'manifests/resource_manifest_latest.csv').open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=fields)
        writer.writeheader()
        writer.writerows(latest)
    print('Verified benchmark recorded in resource manifest and latest snapshot.')


def sync_supplemental(resource_root: str | Path):
    root=Path(resource_root)
    acquisition=json.loads((root/'datasets/url/training/Kaggle_malicious_urls/acquisition.json').read_text(encoding='utf-8'))
    if acquisition['status']!='downloaded_crc_verified': raise ValueError('Supplemental archive is not verified')
    manifest=root/'manifests/resource_manifest.csv'
    with manifest.open(encoding='utf-8-sig',newline='') as stream:
        reader=csv.DictReader(stream); fields=reader.fieldnames; rows=list(reader)
    row=dict(resource='Malicious URLs dataset (sid321axn publisher archive)',category='url_dataset',
        source_url=acquisition['source_url'],license_or_usage='Publisher CC0; aggregated underlying-source rights not independently certified. Research use only pending review.',
        local_path=acquisition['archive'],status=acquisition['status'],bytes=acquisition['bytes'],sha256=acquisition['sha256'],
        notes='Original public publisher ZIP retained, CRC verified and extracted. 651191 rows; only benign/phishing used, not malware/defacement. 86 invalid target rows quarantined. No corpus URLs resolved. Publisher checksum unavailable.')
    if not any(r['local_path']==row['local_path'] and r['sha256']==row['sha256'] for r in rows):
        with manifest.open('a',encoding='utf-8',newline='') as stream: csv.DictWriter(stream,fieldnames=fields).writerow(row)
        rows.append(row)
    with (root/'manifests/resource_manifest_latest.csv').open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=fields); writer.writeheader()
        writer.writerows(current_rows(root,rows))
    print('Supplemental publisher archive recorded in resource manifest and latest snapshot.')


if __name__=='__main__':
    root=Path(r'F:\HACKHATHONS\Resources')
    sync_benchmark(root)
    if (root/'datasets/url/training/Kaggle_malicious_urls/acquisition.json').exists(): sync_supplemental(root)
