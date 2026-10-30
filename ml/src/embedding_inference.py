"""Local-only multilingual E5 encoding for future similarity/retrieval consumers."""
from pathlib import Path
import numpy as np


class E5Encoder:
    def __init__(self,model_path,max_length=512,threads=2):
        if not 8<=max_length<=512: raise ValueError('max_length must be 8..512')
        import torch
        from transformers import AutoModel,AutoTokenizer
        self.path=Path(model_path).resolve(strict=True); self.max_length=max_length
        if not (self.path/'model.safetensors').is_file(): raise FileNotFoundError('Local safetensors weights required')
        torch.set_num_threads(threads)
        self.tokenizer=AutoTokenizer.from_pretrained(str(self.path),local_files_only=True,trust_remote_code=False)
        self.model=AutoModel.from_pretrained(str(self.path),local_files_only=True,trust_remote_code=False).eval()

    def encode(self,texts,role='query',batch_size=16):
        if role not in ('query','passage'): raise ValueError('role must be query or passage')
        if not isinstance(texts,list) or not 1<=len(texts)<=1000 or any(not isinstance(t,str) or not t.strip() or len(t)>500000 for t in texts):
            raise ValueError('Expected 1..1000 nonempty text strings, at most 500000 characters each')
        if not 1<=batch_size<=64: raise ValueError('batch_size must be 1..64')
        import torch
        vectors=[]
        for start in range(0,len(texts),batch_size):
            batch=self.tokenizer([role+': '+text for text in texts[start:start+batch_size]],padding=True,
                truncation=True,max_length=self.max_length,return_tensors='pt')
            with torch.inference_mode():
                hidden=self.model(**batch).last_hidden_state
                mask=batch['attention_mask'].unsqueeze(-1)
                pooled=(hidden*mask).sum(1)/mask.sum(1)
                vectors.append(torch.nn.functional.normalize(pooled,p=2,dim=1).cpu().numpy())
        result=np.concatenate(vectors).astype(np.float32)
        if result.shape!=(len(texts),384) or not np.isfinite(result).all(): raise ValueError('Invalid E5 vector output')
        return result
