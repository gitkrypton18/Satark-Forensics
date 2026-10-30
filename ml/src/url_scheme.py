"""Pure, scheme-neutral URL representation shared by training and inference."""
from urllib.parse import urlsplit,urlunsplit
from sklearn.base import BaseEstimator,TransformerMixin
from .data_audit import canonical_url


def scheme_free(value: str) -> str:
    if not isinstance(value,str): raise ValueError('URL input must be a string')
    p=urlsplit(canonical_url(value))
    return urlunsplit(('',p.netloc,p.path,p.query,''))[2:]


class SchemeNeutralURLs(BaseEstimator,TransformerMixin):
    def fit(self,X,y=None): return self
    def transform(self,X): return [scheme_free(value) for value in X]
