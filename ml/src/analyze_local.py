"""One offline operator entry point for text/URL and local media inputs."""
from pathlib import Path
import argparse,json
from .pipeline import CachedExecutor,analyze
from .media_inference import MediaExtractor,analyze_file
from .evidence_signals import enrich_result
from .language_id import detect_languages
from . import url_checks, email_headers


def analyze_input(request,resource_root,executor=None,extractor=None):
    root=Path(resource_root)
    if not isinstance(request,dict): raise ValueError('Expected request object')
    executor=executor or CachedExecutor(root/'trained_models/deployment_selection.json')
    if request.get('kind') in ('image','pdf','audio','email_file'):
        if not isinstance(request.get('path'),str): raise ValueError('Local media path required')
        extractor=extractor or MediaExtractor(root)
        result=analyze_file(request['path'],request['kind'],executor,extractor,
            languages=request.get('ocr_languages','eng+hin+guj'),language=request.get('audio_language'),translate=request.get('translate_audio',False))
    else:
        result=analyze(request,executor)
    result=enrich_result(request,result,root)
    if request.get('network_checks'):
        urls=[i['normalized'] for i in result.get('observed_indicators',[]) if i['type']=='url']
        if request['kind']=='url': urls.insert(0,request['text'].strip())
        result['network_checks']=url_checks.check_urls(urls,requested=True,operator_enabled=request.get('url_checks_enabled'))
        if result['network_checks']['status']!='ok':
            result['warnings'].append('Live URL checks were requested but not run: '+result['network_checks'].get('reason','unavailable'))
    else: result['network_checks']={'status':'not_requested','results':[]}
    headers=(result.get('media') or {}).get('headers')
    if headers is not None and request.get('network_checks') and request.get('url_checks_enabled',url_checks.enabled()):
        email_headers.apply_dkim_verification(headers,Path(request['path']).read_bytes())
    if request['kind']!='url':
        text=result['media']['text'] if 'media' in result else request['text']
        try:
            language=detect_languages(root,[text[:100000]])
        except (RuntimeError,OSError,ValueError) as error:
            language={'component':'fasttext_lid176','status':'failed','reason':type(error).__name__,'predictions':[]}
        result['language_identification']=language
        identified=language.get('predictions',[])
        if not identified or identified[0]['status']=='uncertain' or identified[0]['language'] not in ('en','hi'):
            result['review_required']=True
            result['warnings'].append('Language is uncertain or outside validated English/Hindi coverage; preserve original text and request review. Language identification does not validate fraud detection.')
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--resources',required=True,type=Path)
    parser.add_argument('--input',required=True,type=Path)
    args=parser.parse_args()
    result=analyze_input(json.loads(args.input.read_text(encoding='utf-8')),args.resources)
    print(json.dumps(result,indent=2,ensure_ascii=True))
