"""Acquire a public publisher-hosted URL archive without opening contained URLs."""
from pathlib import Path
import json
import time
import zipfile
import requests
from .data_audit import file_digest


def acquire(root: Path) -> dict:
    folder=root/'datasets/url/training/Kaggle_malicious_urls'
    folder.mkdir(parents=True,exist_ok=True)
    source='https://www.kaggle.com/datasets/sid321axn/malicious-urls-dataset'
    endpoint='https://www.kaggle.com/api/v1/datasets/download/sid321axn/malicious-urls-dataset'
    result={'source_url':source,'download_url':endpoint,
        'usage':'Research-only pending underlying aggregated-source licensing review; publisher metadata retained. Only benign/phishing labels may be used; malware/defacement are not silently remapped.',
        'publisher_checksum_available':False,'contained_urls_resolved':False}
    session=requests.Session()
    metadata=session.get('https://www.kaggle.com/api/v1/datasets/view/sid321axn/malicious-urls-dataset',timeout=30)
    if metadata.status_code==200 and 'json' in metadata.headers.get('content-type',''):
        (folder/'publisher_metadata.json').write_text(json.dumps(metadata.json(),indent=2),encoding='utf-8')
        result['publisher_license']=metadata.json().get('licenses',metadata.json().get('licenseName','unspecified'))
    else:
        result['publisher_metadata_status']=metadata.status_code
    archive=folder/'malicious-urls-dataset.zip'
    if not archive.exists():
        for attempt in range(3):
            try:
                response=session.get(endpoint,stream=True,timeout=(15,45))
                if response.status_code in (401,403,429):
                    result.update(status='access_restricted',http_status=response.status_code)
                    break
                response.raise_for_status()
                temporary=archive.with_suffix('.partial')
                with temporary.open('wb') as f:
                    for chunk in response.iter_content(1024*1024): f.write(chunk)
                if not zipfile.is_zipfile(temporary): raise ValueError('Publisher response is not a ZIP archive')
                temporary.replace(archive)
                break
            except (requests.RequestException,ValueError) as e:
                result['last_error']=str(e)
                if attempt<2: time.sleep(2)
    if archive.exists():
        with zipfile.ZipFile(archive) as z:
            assert z.testzip() is None,'Archive CRC failure'
            for member in z.infolist():
                destination=(folder/member.filename).resolve()
                if not destination.is_relative_to(folder.resolve()): raise ValueError('Unsafe archive path')
            z.extractall(folder)
        result.update(status='downloaded_crc_verified',bytes=archive.stat().st_size,
                      sha256=file_digest(archive),archive=str(archive),files=[str(p) for p in folder.glob('*.csv')])
    result.setdefault('status','download_failed')
    (folder/'acquisition.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result,indent=2),flush=True)
    return result


if __name__=='__main__': acquire(Path(r'F:\HACKHATHONS\Resources'))
