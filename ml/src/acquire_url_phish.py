"""Acquire the original URL-Phish dataset with publisher SHA-256 verification."""
from pathlib import Path
import json
import requests
from .data_audit import file_digest


def acquire(root):
    root=Path(root); folder=root/'benchmarks/url_phish'; folder.mkdir(parents=True,exist_ok=True)
    response=requests.get('https://data.mendeley.com/public-api/datasets/65z9twcx3r',timeout=30); response.raise_for_status()
    metadata=response.json(); (folder/'publisher_metadata.json').write_text(json.dumps(metadata,indent=2),encoding='utf-8')
    item=next(v for v in metadata['files'] if v['filename']=='Dataset.csv'); details=item['content_details']
    path=folder/'Dataset.csv'
    if not path.exists():
        response=requests.get(details['download_url'],timeout=(15,90)); response.raise_for_status(); path.write_bytes(response.content)
    assert file_digest(path)==details['sha256_hash'] and path.stat().st_size==details['size']
    report={'source_url':'https://data.mendeley.com/datasets/65z9twcx3r/'+str(metadata['version']),
        'download_url':details['download_url'],'doi':metadata['doi']['id'],'version':metadata['version'],
        'license':metadata['data_licence']['short_name'],'path':str(path),'sha256':file_digest(path),'bytes':path.stat().st_size,
        'status':'downloaded_publisher_hash_verified','role':'Fresh author-source external evaluation; no model score read yet. Reserve domains before revised training.',
        'scored':False,'urls_resolved':False}
    (folder/'acquisition.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2),flush=True); return report


if __name__=='__main__': acquire(Path(r'F:\HACKHATHONS\Resources'))
