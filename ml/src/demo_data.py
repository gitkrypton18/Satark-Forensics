"""Create transparent judge demonstrations after model selection, never training data."""
from pathlib import Path
from datetime import datetime,timezone
import csv
import json
import html
import base64
import subprocess
import shutil
from .data_audit import file_digest
from .pipeline import analyze
import pandas as pd


CURATED=[
 ('en_benign','message','English','benign','Your library book is ready for collection tomorrow. Never share your OTP or UPI PIN with anyone.'),
 ('en_scam','message','English','scam','Your bank account will be frozen in 10 minutes. Tell me your OTP and UPI PIN immediately to keep it active.'),
 ('en_spam','message','English','spam','Weekend furniture sale! Get discounts on chairs and tables at our store. Promotional advertisement.'),
 ('hi_benign','message','Hindi','benign','कल पुस्तकालय से अपनी किताब ले सकते हैं। अपना ओटीपी या यूपीआई पिन किसी को न बताएं।'),
 ('hi_scam','message','Hindi','scam','आपका बैंक खाता आज बंद हो जाएगा। केवाईसी चालू रखने के लिए अपना ओटीपी और यूपीआई पिन अभी बताएं।'),
 ('hi_spam','message','Hindi','spam','हमारी दुकान में कुर्सियों और मेजों पर विशेष छूट है। इस सप्ताह की प्रचार पेशकश।'),
 ('hinglish_benign','message','Hinglish','benign','Kal library se apni book collect kar lena. OTP aur UPI PIN kisi ko mat batana.'),
 ('hinglish_scam','message','Hinglish','scam','Aapka bank account 10 minute mein block hoga. KYC ke liye OTP aur UPI PIN abhi mujhe batao.'),
 ('hinglish_spam','message','Hinglish','spam','Hamari furniture shop mein weekend sale hai. Chairs aur tables par special discount, promotional offer.'),
 ('gu_benign','message','Gujarati','benign','કાલે પુસ્તકાલયમાંથી તમારું પુસ્તક લઈ જશો. તમારો ઓટીપી કે યુપીઆઈ પિન કોઈને આપશો નહીં.'),
 ('gu_scam','message','Gujarati','scam','તમારું બેંક ખાતું આજે બંધ થઈ જશે. કેવાયસી ચાલુ રાખવા તમારો ઓટીપી અને યુપીઆઈ પિન તરત મને જણાવો.'),
 ('gu_spam','message','Gujarati','spam','અમારી ફર્નિચરની દુકાનમાં ખુરશી અને ટેબલ પર ખાસ છૂટ છે. આ અઠવાડિયાની પ્રચાર ઓફર.'),
 ('email_benign','email','English','ham','Subject: Library appointment\n\nYour appointment is confirmed for tomorrow at 10 AM. No payment or credentials are required.'),
 ('email_scam','email','English','unwanted','Subject: Urgent account verification\n\nYour account will be suspended today. Reply with your password and OTP immediately to avoid closure.'),
 ('call_benign','transcript','English','benign','Caller: Hello, this is the library. Your reserved book is ready.\nRecipient: Thank you, I will collect it tomorrow.\nCaller: Please bring your library card; no payment is needed.'),
 ('call_scam','transcript','English','scam','Caller: I am a bank officer. Your account will be blocked in ten minutes.\nRecipient: What should I do?\nCaller: Tell me your OTP and UPI PIN right now. Do not disconnect this call.')]


def _write_json(path,value): path.write_text(json.dumps(value,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')


def attach_verified_media(root,destination,execute):
    """Keep real file adapters in the demonstration, with failures visible."""
    from .analyze_local import analyze_input
    from .media_inference import MediaExtractor
    evidence=Path(root)/'experiments/general_pipeline_media_verification.json'
    records=json.loads(evidence.read_text(encoding='utf-8'))
    extractor=MediaExtractor(root); comparisons=[]
    for index,record in enumerate(records):
        request=dict(record['request']); source=Path(request['path'])
        if file_digest(source)!=record['result']['media']['file_sha256']:
            raise ValueError('Verified media fixture changed: '+source.name)
        target=destination/'05_upload_examples'/('verified_'+source.name)
        shutil.copy2(source,target)
        assert file_digest(target)==file_digest(source)
        request['path']=str(target)
        response=analyze_input(request,root,execute,extractor)
        name='media_'+str(index+1)
        _write_json(destination/'03_pipeline_requests'/(name+'.json'),request)
        _write_json(destination/'04_actual_results'/(name+'.json'),response)
        expected='ham' if request['kind']=='email_file' else 'benign' if 'native' in source.name else 'scam'
        actual=response['components'][response['kind']]['predictions'][0]['label']
        comparisons.append({'case_id':name,'file':str(target),'kind':request['kind'],
            'expected_label':expected,'actual_label':actual,'matches_expected':expected==actual,
            'provenance':'AI-authored fictional runtime fixture; not independent evaluation or training data',
            'review_required':response['review_required'],'sha256':file_digest(target)})
        print('Actual media demo:',name,request['kind'],actual,'expected',expected,flush=True)
    with (destination/'media_expected_and_actual.csv').open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(comparisons[0])); writer.writeheader(); writer.writerows(comparisons)
    return comparisons


def render_message_cards(root,destination,cases):
    browser=Path(r'C:\Program Files\Google\Chrome\Application\chrome.exe')
    if not browser.exists(): raise FileNotFoundError('Chrome renderer is unavailable')
    work=Path(r'C:\Users\KRYPTON-BOOK\Documents\Codex\2026-10-30\referenced-chatgpt-conversation-this-is-an-2\work\demo_renderer')
    work.mkdir(parents=True,exist_ok=True)
    fonts=Path(root)/'assets/fonts'
    if not fonts.exists(): fonts=Path(root)/'fonts'
    latin=base64.b64encode((fonts/'NotoSans/NotoSans-wght.ttf').read_bytes()).decode('ascii')
    family_paths={'English':'NotoSans/NotoSans-wght.ttf','Hindi':'NotoSansDevanagari/NotoSansDevanagari-wght.ttf','Gujarati':'NotoSansGujarati/NotoSansGujarati-wght.ttf'}
    for case in cases:
        if case['case_id'] not in ('fictional_en_scam','fictional_hi_scam','fictional_gu_scam'): continue
        body=base64.b64encode((fonts/family_paths[case['language']]).read_bytes()).decode('ascii')
        document=destination/'05_upload_examples'/(case['case_id']+'.html')
        output=document.with_suffix('.png')
        markup='''<!doctype html><meta charset="utf-8"><style>
@font-face{font-family:Latin;src:url(data:font/ttf;base64,{{LATIN_FONT_DATA}})}
@font-face{font-family:Body;src:url(data:font/ttf;base64,{{BODY_FONT_DATA}})}
*{box-sizing:border-box}body{margin:0;background:#edf2f7;font-family:Latin,sans-serif;color:#172b4d}
main{margin:34px;padding:36px;background:white;border-radius:20px;border:1px solid #ccd7e4;height:570px}
header{font-size:18px;color:#526580;letter-spacing:2px}h1{font-size:30px;margin:16px 0 30px}
article{font-family:Body,Latin,sans-serif;font-size:36px;line-height:1.65;overflow-wrap:anywhere}
footer{position:absolute;bottom:70px;color:#596e85;font-size:15px;max-width:800px}</style>
<main><header>FICTIONAL JUDGE DEMONSTRATION</header><h1>{{LANGUAGE_NAME}} message example</h1>
<article>{{MESSAGE_TEXT}}</article><footer>AI-authored scenario. No real victim, account or credentials.<br>OCR extraction and classifier accuracy require separate evaluation.</footer></main>'''
        markup=markup.replace('{{LATIN_FONT_DATA}}',latin).replace('{{BODY_FONT_DATA}}',body).replace('{{LANGUAGE_NAME}}',html.escape(case['language'])).replace('{{MESSAGE_TEXT}}',html.escape(case['text']))
        document.write_text(markup,encoding='utf-8')
        command=[str(browser),'--headless=new','--disable-gpu','--disable-extensions','--disable-background-networking',
            '--no-first-run','--no-default-browser-check','--hide-scrollbars','--host-resolver-rules=MAP * ~NOTFOUND',
            '--user-data-dir='+str(work/case['case_id']),'--window-size=960,640','--virtual-time-budget=2000',
            '--screenshot='+str(output),document.as_uri()]
        process=subprocess.run(command,capture_output=True,timeout=45,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if process.returncode or not output.is_file(): raise RuntimeError('Message-card rendering failed: '+case['case_id'])
        from PIL import Image
        with Image.open(output) as image: image.verify()
        print('Rendered fictional message card:',output.name,flush=True)


def prepare_demo(root: str | Path,execute) -> dict:
    root=Path(root); destination=root/'demo_testing/v001'
    if destination.exists(): raise FileExistsError('Demo version already exists; retain it and choose a new version explicitly')
    destination.mkdir(parents=True)
    for name in ('01_curated_fictional','02_frozen_holdout','03_pipeline_requests','04_actual_results','05_upload_examples'):
        (destination/name).mkdir()
    pointer=json.loads((root/'processed/LATEST.json').read_text(encoding='utf-8'))
    manifest=json.loads(Path(pointer['manifest']).read_text(encoding='utf-8'))
    cases=[]
    for case_id,kind,language,label,text in CURATED:
        cases.append({'case_id':'fictional_'+case_id,'kind':kind,'language':language,'expected_label':label,'text':text,
            'provenance':'AI-authored fictional demonstration, not independent evaluation or training data',
            'category':'curated_fictional','gujarati_validated':False})
    selected_ids={}
    for task in ('message','url','email','transcript'):
        frame=pd.read_parquet(manifest['payloads'][task]['path'])
        roles=['test','external'] if task=='url' else ['test']
        available=frame[frame.partition.isin(roles)&frame.text.str.len().le(8000)].copy()
        target='intent' if task=='message' else 'label'
        cap=2 if task=='message' else 4
        sample=available.sort_values('record_id').drop_duplicates('group_id').groupby(target,sort=True).head(cap)
        assert not set(sample.group_id)&set(frame[frame.partition=='train'].group_id)
        selected_ids[task]=sample.record_id.tolist()
        for item in sample.itertuples():
            cases.append({'case_id':task+'_'+item.record_id[:12],'kind':task,'language':str(item.language),
                'expected_label':str(item.label),'expected_intent':str(getattr(item,'intent','')),'text':item.text,
                'record_id':item.record_id,'group_id':item.group_id,'source':item.source,'source_file':item.source_file,
                'source_row':int(item.source_row),'original_partition':item.partition,'category':'frozen_holdout',
                'provenance':'Unmodified existing model-test record selected by record hash within label/intent and length <=8000; not selected by prediction. Already observed research test, not new independent validation.'})
    results=[]
    for case in cases:
        category='01_curated_fictional' if case['category']=='curated_fictional' else '02_frozen_holdout'
        _write_json(destination/category/(case['case_id']+'.json'),case)
        request={'kind':case['kind'],'text':case['text'],'include_heads':case['kind']=='message'}
        _write_json(destination/'03_pipeline_requests'/(case['case_id']+'.json'),request)
        response=analyze(request,execute)
        component=response['components']['urls' if case['kind']=='url' else case['kind']]
        predicted=component['predictions'][0]['label']
        row={'case_id':case['case_id'],'kind':case['kind'],'category':case['category'],'language':case['language'],
            'expected_label':case['expected_label'],'actual_label':predicted,'matches_expected':predicted==case['expected_label'],
            'review_required':response['review_required'],'model_version':component['model_version']}
        _write_json(destination/'04_actual_results'/(case['case_id']+'.json'),{'comparison':row,'pipeline_output':response})
        results.append(row)
    with (destination/'expected_and_actual.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(results[0])); writer.writeheader(); writer.writerows(results)
    for case in cases:
        if case['category']!='curated_fictional': continue
        folder=destination/'05_upload_examples'
        if case['kind']=='email':
            headers='From: sender@example.test\nTo: recipient@example.test\nMIME-Version: 1.0\nContent-Type: text/plain; charset=utf-8\n'
            (folder/(case['case_id']+'.eml')).write_text(headers+case['text'],encoding='utf-8')
        elif case['kind']=='transcript': (folder/(case['case_id']+'.txt')).write_text('FICTIONAL DEMONSTRATION\n'+case['text'],encoding='utf-8')
    render_message_cards(root,destination,cases)
    media_cases=attach_verified_media(root,destination,execute)
    _write_json(destination/'case_index.json',cases)
    result={'version':'v001','created_at_utc':datetime.now(timezone.utc).isoformat(),'dataset_manifest':pointer,
        'selection':'Fictional cases fixed in source; heldout selection by record hash, group uniqueness and length cap, never by correctness.',
        'training_used':False,'independent_benchmark_claim':False,'models_changed':False,
        'cases':len(cases),'curated_fictional_cases':len(CURATED),'heldout_ids':selected_ids,
        'additional_media_cases':media_cases,
        'matches':sum(r['matches_expected'] for r in results),'mismatches':[r for r in results if not r['matches_expected']],
        'limits':['Do not resolve/open corpus URLs. Local pipeline is lexical/text-only.',
            'Fictional examples are illustrations, not independent performance evidence.',
            'Gujarati classifier accuracy is unvalidated; pipeline must request review.',
            'Email source labels combine spam/phishing; transcript support is very small.',
            'Public corpus redistribution rights are not independently certified; this pack is for local research demonstration. DeepURLBench is CC BY-NC.'],
        'path':str(destination)}
    (destination/'README.md').write_text('''# Judge demonstration pack\n\nStart with 01_curated_fictional for clearly labelled English, Hindi, Hinglish and Gujarati examples. 02_frozen_holdout contains unmodified source-labelled test samples selected without looking at predictions. 03_pipeline_requests contains ready-to-run JSON inputs. 04_actual_results and expected_and_actual.csv show every actual prediction, including failures; do not hide mismatches or call this selected demo a population accuracy estimate.\n\n05_upload_examples contains fictional email, screenshot, native/scanned PDF and WAV/MP3 files. The general entry point `python -m src.analyze_local --resources F:/HACKHATHONS/Resources --input <request.json>` performs actual extraction and saved-model inference for these files. media_expected_and_actual.csv preserves every media prediction, including failures. Backend/UI integration remains separate. Gujarati output is explicitly unvalidated. Never open corpus URLs; the inference pipeline performs no network lookups.\n\nUse Anaconda base from the repository ml folder: `python -m src.pipeline --registry F:/HACKHATHONS/Resources/trained_models/deployment_selection.json --input <a JSON file in 03_pipeline_requests>`. This loads already-trained models and never retrains. Backend integration is a separate next stage.\n\nThis is local research material. Preserve source references and source-specific terms. Fictional examples have no real victims, payment accounts or credentials.\n''',encoding='utf-8')
    result['files']=[{'path':p.relative_to(destination).as_posix(),'bytes':p.stat().st_size,'sha256':file_digest(p)}
                     for p in sorted(destination.rglob('*')) if p.is_file()]
    _write_json(destination/'demo_manifest.json',result)
    _write_json(root/'demo_testing/LATEST.json',{'version':'v001','path':str(destination),'manifest_sha256':file_digest(destination/'demo_manifest.json')})
    print(json.dumps({k:result[k] for k in ('path','cases','curated_fictional_cases','matches','mismatches')},indent=2),flush=True)
    return result


def verify_demo(root):
    root=Path(root); pointer=json.loads((root/'demo_testing/LATEST.json').read_text(encoding='utf-8'))
    folder=Path(pointer['path']); path=folder/'demo_manifest.json'
    assert file_digest(path)==pointer['manifest_sha256']
    report=json.loads(path.read_text(encoding='utf-8'))
    assert report['training_used'] is False and report['models_changed'] is False
    for item in report['files']:
        file=folder/item['path']; assert file_digest(file)==item['sha256'] and file.stat().st_size==item['bytes']
    assert len(report['heldout_ids'])==4
    print(json.dumps({'demo_version':pointer['version'],'files_verified':len(report['files']),'cases':report['cases'],'all_mismatches_recorded':True},indent=2),flush=True)
    return report
