"""Acquire original SMS author records with publisher hashes; never execute corpus code."""
from pathlib import Path
import json
import zipfile
import requests
import hashlib
from .data_audit import file_digest


def acquire(root):
    destination=Path(root)/'datasets/messages/mendeley_smishing_original'
    destination.mkdir(parents=True,exist_ok=True)
    api='https://data.mendeley.com/public-api/datasets/f45bkkt8pr'
    session=requests.Session()
    response=session.get(api,timeout=45); response.raise_for_status(); metadata=response.json()
    if metadata['version']!=1: raise ValueError('Unexpected dataset revision; review before acquisition')
    (destination/'publisher_metadata.json').write_text(json.dumps(metadata,indent=2),encoding='utf-8')
    files=[]
    for item in metadata['files']:
        name=item['filename']; content=item['content_details']
        if Path(name).name!=name: raise ValueError('Unsafe publisher filename')
        path=destination/name
        if not path.is_file() or file_digest(path)!=content['sha256_hash']:
            response=session.get(content['download_url'],timeout=90); response.raise_for_status()
            partial=path.with_suffix(path.suffix+'.partial'); partial.write_bytes(response.content)
            if partial.stat().st_size!=content['size'] or file_digest(partial)!=content['sha256_hash']:
                raise ValueError('Publisher size/hash mismatch: '+name)
            partial.replace(path)
        files.append({'path':str(path),'source_url':content['download_url'],'bytes':path.stat().st_size,
            'sha256':file_digest(path),'status':'downloaded_publisher_hash_verified'})
    archive=destination/'Dataset_5971.zip'; output=destination/'extracted'
    output.mkdir(exist_ok=True)
    with zipfile.ZipFile(archive) as z:
        if z.testzip() is not None: raise ValueError('Archive CRC failed')
        for member in z.infolist():
            target=(output/member.filename).resolve()
            if not target.is_relative_to(output.resolve()): raise ValueError('Unsafe archive path')
        z.extractall(output)
    report={'source_url':'https://data.mendeley.com/datasets/f45bkkt8pr/1',
        'doi':'10.17632/f45bkkt8pr.1','license':'CC BY 4.0 per original author dataset page',
        'authors':['Sandhya Mishra','Devpriya Soni'],'files':files,'archive_crc_verified':True,
        'corpus_urls_resolved':False,'publisher_scripts_executed':False,
        'role':'Acquired for original-label/overlap audit. No independence or training role assumed before audit.',
        'extracted_files':[str(p) for p in sorted(output.rglob('*')) if p.is_file()]}
    (destination/'acquisition.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2),flush=True)
    return report


def acquire_ncsu(root):
    destination=Path(root)/'benchmarks/ncsu_sms_phishing'
    destination.mkdir(parents=True,exist_ok=True)
    session=requests.Session()
    api='https://api.github.com/repos/wspr-ncsu/sms-phishing'
    response=session.get(api+'/commits/main',timeout=45); response.raise_for_status()
    revision=response.json()['sha']
    response=session.get(api+'/contents?ref='+revision,timeout=45); response.raise_for_status()
    metadata=response.json()
    (destination/'publisher_metadata.json').write_text(json.dumps({'revision':revision,'files':metadata},indent=2),encoding='utf-8')
    files=[]
    for item in metadata:
        name=item['name']
        if name not in ('LICENSE','README.md','phishing_messages.csv','phishing_campaigns.csv','research-paper.pdf'): continue
        url='https://raw.githubusercontent.com/wspr-ncsu/sms-phishing/'+revision+'/'+name
        path=destination/name
        if not path.exists():
            response=session.get(url,timeout=90); response.raise_for_status(); path.write_bytes(response.content)
        body=path.read_bytes()
        blob=hashlib.sha1(b'blob '+str(len(body)).encode()+b'\0'+body).hexdigest()
        if len(body)!=item['size'] or blob!=item['sha']: raise ValueError('Publisher blob mismatch: '+name)
        files.append({'path':str(path),'bytes':len(body),'sha256':file_digest(path),
            'source_url':url,'publisher_blob_sha1':blob,'status':'downloaded_publisher_blob_verified'})
    report={'source_url':'https://github.com/wspr-ncsu/sms-phishing','revision':revision,
        'license':'MIT repository license retained; cite On SMS Phishing Tactics and Infrastructure, IEEE S&P 2024.',
        'role':'Reserved original-author phishing/campaign source pending overlap audit; no model prediction read.',
        'data_limits':'Phishing-positive-only source, not a benign-versus-phishing false-positive benchmark.',
        'corpus_urls_resolved':False,'files':files}
    (destination/'acquisition.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2),flush=True)
    return report
