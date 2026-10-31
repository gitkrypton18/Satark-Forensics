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
        return {'text':self.ocr(path,languages),'method':'local_tesseract','languages':languages,'pages':1}
    def extract_pdf(self,path,languages='eng+hin+guj'):
        import fitz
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
        return {'text':'\n\n'.join(texts),'method':'pdf_text_or_ocr','page_methods':methods,'pages':min(total,20),'pages_total':total,'truncated_pages':total>20}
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
            'method':'local_mime_parser','attachments_executed':False,'remote_content_loaded':False}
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
    result=analyze({'kind':target,'text':extracted['text'],'include_heads':target=='message'},executor)
    result['media']=extracted
    result['warnings'].append('Extraction/ASR introduces errors; these adapters do not establish real-world multimodal fraud accuracy.')
    if kind=='audio' or extracted.get('truncated_text') or extracted.get('truncated_pages') or extracted.get('translation_requested'):
        result['review_required']=True
    return result
