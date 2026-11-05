"""Source-linked observations and exact offline reputation, separate from ML scores."""
from pathlib import Path
import csv
import re
from .data_audit import canonical_url,file_digest
from .lexicon_rules import notices as scan_notices, scan as scan_rules

VERSION='offline_observations_v1'


def extract_indicators(text):
    """Candidates retain their exact source offsets; no ownership is inferred."""
    patterns={
        'email_candidate':r'(?<![\w.+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,63}\b',
        'phone_candidate':r'(?<!\d)(?:\+91[ -]?)?[6-9]\d{4}[ -]?\d{5}(?!\d)',
        'upi_candidate':r'(?i)(?<![\w.-])[a-z0-9._-]{2,256}@(?:okaxis|okhdfcbank|oksbi|okicici|ybl|ibl|axl|paytm|upi)(?![\w-]|\.[\w-])',
        'url':r'https?://[^\s<>"\u201c\u201d]+'}
    found=[]
    for kind,pattern in patterns.items():
        for match in re.finditer(pattern,text):
            value=match.group()
            if kind=='url':
                value=value.rstrip('.,;)]}')
                try: normalized=canonical_url(value)
                except (ValueError,UnicodeError): continue
            elif kind=='phone_candidate': normalized=re.sub(r'\D','',value)[-10:]   # same key with or without +91, as the graph uses
            else: normalized=value.casefold()
            found.append({'type':kind,'value':value,'normalized':normalized,
                'start':match.start(),'end':match.start()+len(value),'producer':VERSION,
                'meaning':'Observed candidate only; no ownership, authenticity or maliciousness inferred.'})
    return sorted(found,key=lambda item:(item['start'],item['type']))


def offline_reputation(root,urls):
    root=Path(root)
    path=root/'threat_intel/openphish/feed.txt'
    manifest=root/'manifests/resource_manifest_latest.csv'
    result={'producer':VERSION,'network_requests':False,'results':[],
        'sources':{'phishtank':{'status':'unavailable','reason':'No validated local feed adapter/snapshot'},
                   'urlhaus':{'status':'unavailable','reason':'No validated local feed adapter/snapshot'}}}
    source={'status':'unavailable','path':str(path),'freshness':'unknown',
            'meaning':'Exact URL snapshot lookup only; no match never establishes safety.'}
    result['sources']['openphish']=source
    if not path.is_file() or not manifest.is_file():
        source['reason']='Snapshot or acquisition manifest missing'
        return result
    # The acquisition manifest records the path on the machine that downloaded the feed (for example a Windows drive
    # path). Compare by the path inside the resource tree so the same snapshot is found on Linux or in a container;
    # the SHA-256 check below is what proves it is the right file.
    relative=path.relative_to(root).as_posix().casefold()
    def same_resource(recorded):
        return (recorded or '').replace('\\','/').casefold().endswith('/'+relative) or (recorded or '').replace('\\','/').casefold()==relative
    with manifest.open(encoding='utf-8-sig',newline='') as stream:
        matches=[r for r in csv.DictReader(stream) if same_resource(r.get('local_path'))]
    if not matches or not matches[-1].get('sha256'):
        source['reason']='No acquisition hash; unverified feed not consumed'
        return result
    expected=matches[-1]['sha256'].lower()
    if file_digest(path)!=expected:
        source.update(status='integrity_failed',reason='Snapshot hash differs from acquisition manifest')
        return result
    known=set(); invalid=0
    for line in path.read_text(encoding='utf-8-sig').splitlines():
        if not line.strip() or line.startswith('#'): continue
        try: known.add(canonical_url(line.strip()))
        except (ValueError,UnicodeError): invalid+=1
    source.update(status='available_snapshot',sha256=expected,source_url=matches[-1]['source_url'],
        license_or_usage=matches[-1]['license_or_usage'],url_count=len(known),invalid_lines=invalid,
        reason='Capture timestamp not established; this is not a live/current reputation claim')
    for url in dict.fromkeys(urls):
        value=canonical_url(url)
        result['results'].append({'url':value,'source':'openphish','snapshot_sha256':expected,
            'status':'listed_in_snapshot' if value in known else 'not_listed_in_snapshot',
            'freshness':'unknown','safe_verdict':False})
    return result


def enrich_result(request,result,root):
    text=result['media']['text'] if 'media' in result else request['text']
    indicators=extract_indicators(text)
    urls=[item['normalized'] for item in indicators if item['type']=='url']
    urls+=request.get('urls',[])
    if request['kind']=='url': urls.append(request['text'])
    reputation=offline_reputation(root,urls)
    listed=[item for item in reputation['results'] if item['status']=='listed_in_snapshot']
    if listed:
        result['review_required']=True
        result['warnings'].append('An exact URL appears in the preserved OpenPhish snapshot; its freshness is unknown. Review source evidence.')
    for code in ((result.get('media') or {}).get('qr') or {}).get('codes',[]):
        if code['kind']=='upi_payment' and (code.get('parsed') or {}).get('payee'):
            indicators.append({'type':'qr_upi_payment','value':code['parsed']['payee'],'normalized':code['parsed']['payee'].casefold(),
                'detail':code['parsed'],'producer':VERSION,
                'meaning':'A QR code requests a UPI payment to this handle; the payee name inside a QR code is not verified.'})
    result['observed_indicators']=indicators
    result['rule_signals']=scan_rules(text) if request['kind']!='url' else []
    result['rule_notices']=scan_notices(text) if request['kind']!='url' else []
    result['reputation']=reputation
    result['evidence_provenance']={'producer':VERSION,'text_offsets':'Unicode code points in input text, or media.text for extracted files',
        'indicator_types':'URL, email candidate, Indian phone candidate, selected UPI-handle candidates',
        'limits':'Candidate extraction is incomplete; no person/organization attribution, verified payment owner, live redirect, email authentication or campaign confirmation.'}
    return result
