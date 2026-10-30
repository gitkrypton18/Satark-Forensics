"""Acquire the original authors' public research benchmark with LFS hash checks.

CC BY-NC 4.0: preserve attribution and restrictions. No URL inside the data is
resolved or fetched. Only publisher API/model-hosted dataset files are accessed.
"""
from __future__ import annotations
import hashlib
import json
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import urlopen


def acquire(root: str | Path):
    root=Path(root)
    dest=root/'benchmarks/deepurlbench'
    dest.mkdir(parents=True,exist_ok=True)
    source='https://huggingface.co/datasets/DeepInstinct/DeepURLBench'
    api='https://huggingface.co/api/datasets/DeepInstinct/DeepURLBench/tree/main?recursive=true&expand=false'
    with urlopen(api,timeout=30) as response:
        listing=json.load(response)
    entry=next(item for item in listing if item.get('path')=='urls_without_dns.parquet')
    expected=entry['lfs']['oid']
    size=entry['size']
    if shutil.disk_usage(root).free<size*2+1_000_000_000:
        raise RuntimeError('Insufficient free disk space for benchmark and processing')
    final=dest/entry['path']
    part=dest/(entry['path']+'.part')
    record={'source_url':source,'file_url':source+'/resolve/main/'+entry['path']+'?download=true',
            'license':'CC BY-NC 4.0; original author dataset; research/non-commercial restrictions apply',
            'expected_bytes':size,'expected_sha256':expected,'local_path':str(final),
            'purpose':'Fresh research evaluation candidate after a severe observed source-shift failure. Filter benign/phishing only, exclude overlap, freeze before scoring.',
            'observed_at_utc':datetime.now(timezone.utc).isoformat(),'status':'downloading'}
    manifest=dest/'acquisition.json'
    manifest.write_text(json.dumps(record,indent=2),encoding='utf-8')
    print(json.dumps(record,indent=2),flush=True)
    if not final.exists():
        command=['curl.exe','-L','--fail','--retry','3','--retry-delay','5','--connect-timeout','20',
                 '--max-time','1800','--continue-at','-','--output',str(part),record['file_url']]
        result=subprocess.run(command)
        if result.returncode:
            record['status']='download_failed_partial_retained'
            manifest.write_text(json.dumps(record,indent=2),encoding='utf-8')
            raise RuntimeError('Benchmark download failed; partial file retained for resume')
        candidate=part
    else:
        candidate=final
    with candidate.open('rb') as stream:
        actual=hashlib.file_digest(stream,'sha256').hexdigest()
    if candidate.stat().st_size!=size or actual!=expected:
        record.update(status='integrity_failed',actual_bytes=candidate.stat().st_size,actual_sha256=actual)
        manifest.write_text(json.dumps(record,indent=2),encoding='utf-8')
        raise RuntimeError('Publisher LFS size/hash verification failed')
    if candidate==part:
        part.rename(final)
    with urlopen(source+'/resolve/main/README.md',timeout=30) as response:
        (dest/'README.md').write_bytes(response.read())
    import pyarrow.parquet as pq
    parquet=pq.ParquetFile(final)
    record.update(status='downloaded_publisher_hash_verified',actual_bytes=final.stat().st_size,
                  actual_sha256=actual,rows=parquet.metadata.num_rows,columns=parquet.schema.names,
                  row_groups=parquet.metadata.num_row_groups)
    manifest.write_text(json.dumps(record,indent=2),encoding='utf-8')
    print(json.dumps(record,indent=2),flush=True)
    return record


if __name__=='__main__':
    acquire(Path(r'F:\HACKHATHONS\Resources'))
