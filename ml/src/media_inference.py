"""Offline local-file extraction adapters; classifiers remain separate research models."""
from pathlib import Path
import json
import os
import shutil
import subprocess
import tempfile
import hashlib
from email import policy
from email.parser import BytesParser
from html.parser import HTMLParser
import numpy as np
from .pipeline import analyze
from . import qr_extraction, email_headers
from .data_audit import canonical_url


def digest_file(path):
    with Path(path).open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()


class _HTMLText(HTMLParser):
    def __init__(self): super().__init__(); self.parts=[]; self.skip=0
    def handle_starttag(self,tag,attrs):
        if tag in ('script','style'): self.skip+=1
        if tag=='a':
            for key,value in attrs:
                if key=='href' and value and value.startswith(('http://','https://')): self.parts.append(value)
    def handle_endtag(self,tag):
        if tag in ('script','style'): self.skip=max(0,self.skip-1)
    def handle_data(self,data):
        if not self.skip: self.parts.append(data)


class MediaExtractor:
    def __init__(self,resource_root):
        self.root=Path(resource_root).resolve(strict=True)
        self.native=self.root/'runtime/media_native/Library/bin'
        self.tessdata=self.root/'assets/ocr/tessdata_fast'
        if not self.tessdata.exists(): self.tessdata=self.root/'ocr/tessdata_fast'
        self.whisper=None
    def _tool(self,name):
        """Bundled Windows build if present, otherwise the system install (apt install tesseract-ocr ffmpeg)."""
        bundled=self.native/(name+'.exe')
        # The bundled build is a Windows program: never try to run it elsewhere, even if the file is visible
        # (for example through a bind mount of a Windows folder into a Linux container).
        if os.name=='nt' and bundled.is_file(): return bundled
        found=shutil.which(name)
        return Path(found) if found else None
    def _command(self,args,timeout=120):
        env=os.environ.copy(); env['PATH']=str(self.native)+os.pathsep+env.get('PATH','')
        return subprocess.run([str(v) for v in args],env=env,capture_output=True,timeout=timeout,
                              creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    def ocr(self,path,languages='eng+hin+guj'):
        if languages not in ('eng','hin','guj','eng+hin','eng+guj','eng+hin+guj'): raise ValueError('Unsupported OCR language selection')
        executable=self._tool('tesseract')
        if executable is None: raise FileNotFoundError('Native Tesseract runtime is unavailable')
        process=self._command([executable,path,'stdout','--tessdata-dir',self.tessdata,'-l',languages,'--oem','1','--psm','6'],120)
        if process.returncode: raise RuntimeError('OCR extraction failed: '+process.stderr.decode('utf-8',errors='replace')[-1000:])
        return process.stdout.decode('utf-8',errors='replace').strip()
    def extract_image(self,path,languages='eng+hin+guj'):
        from PIL import Image
        with Image.open(path) as image:
            if image.width*image.height>25000000: raise ValueError('Image exceeds 25 megapixels')
        qr=qr_extraction.scan_image(path)
        try: text,ocr_error=self.ocr(path,languages),None
        except (RuntimeError,FileNotFoundError) as error:
            if not qr['codes']: raise  # nothing else was read: keep the original failure
            text,ocr_error='',type(error).__name__
        return self._with_qr({'text':text,'method':'local_tesseract','languages':languages,'pages':1},qr,ocr_error)
    @staticmethod
    def _with_qr(result,qr,ocr_error):
        """Attach the QR scan to an extraction. Each decoded payload is also appended to the text as a
        `[QR] ...` line, so the normal indicator extraction finds URLs and payment handles in it."""
        result['qr']=qr
        if ocr_error: result['ocr_error']=ocr_error
        had_text=bool(result['text'].strip())
        lines=['[QR] '+code['payload'] for code in qr['codes']]
        if lines:
            result['text']=(result['text'].rstrip()+'\n\n' if had_text else '')+'\n'.join(lines)
        result['text_source']='ocr' if not lines else 'ocr+qr' if had_text else 'qr_only'
        return result
    def extract_pdf(self,path,languages='eng+hin+guj'):
        try: import pymupdf as fitz  # current name; `fitz` is deprecated
        except ImportError: import fitz
        texts=[]; methods=[]
        with fitz.open(path) as document:
            total=len(document)
            if document.needs_pass: raise ValueError('Password-protected PDF requires the operator to unlock it')
            for i,page in enumerate(document):
                if i>=20: break
                text=page.get_text().strip()
                if len(text)>=20: methods.append('native_pdf_text')
                else:
                    with tempfile.TemporaryDirectory(prefix='satark_pdf_ocr_') as directory:
                        image=Path(directory)/'page.png'; page.get_pixmap(matrix=fitz.Matrix(2,2)).save(image)
                        text=self.ocr(image,languages)
                    methods.append('local_tesseract')
                texts.append(text)
        result={'text':'\n\n'.join(texts),'method':'pdf_text_or_ocr','page_methods':methods,'pages':min(total,20),'pages_total':total,'truncated_pages':total>20}
        return self._with_qr(result,qr_extraction.scan_pdf(path),None)
    def extract_email(self,path):
        message=BytesParser(policy=policy.default).parsebytes(Path(path).read_bytes())
        parts=[]
        candidates=message.walk() if message.is_multipart() else [message]
        for part in candidates:
            if part.get_content_disposition()=='attachment': continue
            if part.get_content_type() not in ('text/plain','text/html'): continue
            text=part.get_content()
            if not isinstance(text,str): continue
            if part.get_content_type()=='text/html':
                parser=_HTMLText(); parser.feed(text); text=' '.join(parser.parts)
            parts.append(text)
        return {'text':'Subject: '+str(message.get('Subject',''))+'\n\n'+'\n'.join(parts),
            'method':'local_mime_parser','attachments_executed':False,'remote_content_loaded':False,
            'headers':email_headers.analyze_message(message)}
    def extract_audio(self,path,language=None,translate=False):
        ffmpeg=self._tool('ffmpeg')
        if ffmpeg is None: raise FileNotFoundError('Native audio decoder is unavailable')
        process=self._command([ffmpeg,'-hide_banner','-nostdin','-loglevel','error','-protocol_whitelist','file,pipe',
            '-i',path,'-t','600','-vn','-ac','1','-ar','16000','-f','f32le','pipe:1'],120)
        if process.returncode: raise RuntimeError('Audio decoding failed: '+process.stderr.decode('utf-8',errors='replace')[-1000:])
        wave=np.frombuffer(process.stdout,dtype='<f4').copy()
        if len(wave)<1600 or not np.isfinite(wave).all() or float(np.sqrt(np.mean(wave**2)))<1e-6:
            raise ValueError('No usable audio signal')
        import torch
        if self.whisper is None:
            from transformers import AutoProcessor,AutoModelForSpeechSeq2Seq
            model_path=self.root/'models/asr/whisper-base'
            processor=AutoProcessor.from_pretrained(str(model_path),local_files_only=True,trust_remote_code=False)
            model=AutoModelForSpeechSeq2Seq.from_pretrained(str(model_path),local_files_only=True,trust_remote_code=False).eval()
            torch.set_num_threads(2); self.whisper=(processor,model)
        processor,model=self.whisper; segments=[]
        for start in range(0,len(wave),30*16000):
            part=wave[start:start+30*16000]
            inputs=processor(part,sampling_rate=16000,return_tensors='pt',return_attention_mask=True)
            kwargs={'task':'translate' if translate else 'transcribe','do_sample':False,'max_new_tokens':256,'return_timestamps':False}
            if language: kwargs['language']=language
            with torch.inference_mode(): tokens=model.generate(**inputs,**kwargs)
            text=processor.batch_decode(tokens,skip_special_tokens=True)[0].strip()
            segments.append({'start':start/16000,'end':(start+len(part))/16000,'text':text})
        return {'text':' '.join(v['text'] for v in segments),'method':'local_whisper_base','segments':segments,
            'duration_seconds':len(wave)/16000,'language_setting':language or 'auto','translation_requested':bool(translate),
            'limits':'At most first 600 seconds, 30-second chunks; generic pretrained ASR without Indian scam-call domain validation.'}
    def extract(self,path,kind,languages='eng+hin+guj',language=None,translate=False):
        path=Path(path).resolve(strict=True)
        if not path.is_file() or path.stat().st_size>100*1024**2: raise ValueError('Expected a local file of at most 100 MiB')
        suffix=path.suffix.lower()
        if kind=='image' and suffix in ('.png','.jpg','.jpeg','.tif','.tiff','.bmp','.webp'): result=self.extract_image(path,languages)
        elif kind=='pdf' and suffix=='.pdf': result=self.extract_pdf(path,languages)
        elif kind=='email_file' and suffix=='.eml': result=self.extract_email(path)
        elif kind=='audio' and suffix in ('.wav','.mp3','.m4a','.flac','.ogg','.aac','.mp4'): result=self.extract_audio(path,language,translate)
        else: raise ValueError('Unsupported media kind/file extension')
        if not result['text'].strip(): raise ValueError('No readable content extracted; no benign label is inferred')
        if len(result['text'])>100000:
            result['text']=result['text'][:75000]+'\n[content truncated]\n'+result['text'][-25000:]; result['truncated_text']=True
        result.update(file_sha256=digest_file(path),file_name=path.name,kind=kind)
        return result


def analyze_file(path,kind,executor,extractor,**options):
    extracted=extractor.extract(path,kind,**options)
    target='transcript' if kind=='audio' else 'email' if kind=='email_file' else 'message'
    request={'kind':target,'text':extracted['text'],'include_heads':target=='message'}
    qr=extracted.get('qr') or {}
    qr_urls=[]
    for code in qr.get('codes',[]):
        if code['kind']!='url': continue
        try: canonical_url(code['payload']); qr_urls.append(code['payload'])
        except (ValueError,UnicodeError): pass   # an unparsable URL is still shown as a QR payload
    if qr_urls: request['urls']=qr_urls[:100]
    result=analyze(request,executor)
    result['media']=extracted
    if kind in ('image','pdf'):
        if qr.get('status') in ('unavailable','failed'):
            result['review_required']=True
            result['warnings'].append(f"QR scanning was {qr['status']} ({qr.get('reason','unknown')}): a QR code in this evidence, if any, was not examined.")
        elif qr.get('codes'):
            result['warnings'].append('QR codes were decoded locally and their destinations were not opened. A QR code can hide a link or a payment request.')
            result['review_required']=True
        if extracted.get('ocr_error'):
            result['review_required']=True
            result['warnings'].append(f"Text extraction (OCR) failed ({extracted['ocr_error']}); only the QR code content was analysed.")
    if kind=='email_file':
        flags=(extracted.get('headers') or {}).get('flags',[])
        notable=[f for f in flags if f['code'] not in ('no_dkim_signature',)]
        if notable:
            result['review_required']=True
            result['warnings'].append('Email header findings (claims read from the message, not verified): '+'; '.join(f['detail'] for f in notable[:4]))
        result['warnings'].append('SPF, DKIM and DMARC results shown are claims inside the message; this system did not verify them.')
    result['warnings'].append('Extraction/ASR introduces errors; these adapters do not establish real-world multimodal fraud accuracy.')
    if kind=='audio' or extracted.get('truncated_text') or extracted.get('truncated_pages') or extracted.get('translation_requested'):
        result['review_required']=True
    return result
