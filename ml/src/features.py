"""Shared training/inference features. No network or reputation lookups."""
from __future__ import annotations
import ipaddress
import math
import re
from collections import Counter
from urllib.parse import urlsplit, unquote

import numpy as np
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.feature_extraction import DictVectorizer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier

from .data_audit import canonical_url


def entropy(value: str) -> float:
    n = len(value)
    return -sum((count/n)*math.log2(count/n) for count in Counter(value).values()) if n else 0.0


class URLFeatures(BaseEstimator, TransformerMixin):
    """Lexical features computable identically for new, unseen URL strings."""
    def fit(self, X, y=None):
        return self

    def transform(self, X):
        rows = []
        for value in X:
            if not isinstance(value, str):
                raise ValueError('URL input must be a string')
            canonical = canonical_url(value)
            parsed = urlsplit(canonical)
            host = parsed.hostname or ''
            decoded = unquote(parsed.path+'?'+parsed.query).casefold()
            try:
                ipaddress.ip_address(host)
                is_ip = 1
            except ValueError:
                is_ip = 0
            n = max(1,len(value))
            host_n = max(1,len(host))
            row = dict(url_length=len(value), host_length=len(host), path_length=len(parsed.path),
                       query_length=len(parsed.query), host_dots=host.count('.'), host_hyphens=host.count('-'),
                       host_digit_ratio=sum(c.isdigit() for c in host)/host_n,
                       url_digit_ratio=sum(c.isdigit() for c in value)/n,
                       special_ratio=sum(not c.isalnum() for c in value)/n,
                       path_depth=parsed.path.count('/'), query_parameters=parsed.query.count('&')+bool(parsed.query),
                       percent_count=value.count('%'), at_count=value.count('@'), equal_count=value.count('='),
                       question_count=value.count('?'), slash_count=value.count('/'),
                       host_entropy=entropy(host), url_entropy=entropy(value),
                       longest_host_label=max(map(len,host.split('.')),default=0),
                       is_ip=is_ip, is_https=int(parsed.scheme=='https'), has_port=int(parsed.port is not None),
                       has_userinfo=int('@' in parsed.netloc), punycode=int('xn--' in host),
                       has_fragment=int('#' in value), nested_http=int('http' in decoded),
                       tld=host.rsplit('.',1)[-1] if '.' in host else '<none>')
            for word in ('login','verify','account','secure','update','payment','bank','password'):
                row['token_'+word] = int(word in (host+' '+decoded))
            rows.append(row)
        return rows


class URLStringValidator(BaseEstimator, TransformerMixin):
    def fit(self,X,y=None):
        return self

    def transform(self,X):
        values=list(X)
        for value in values:
            if not isinstance(value,str):
                raise ValueError('URL input must be a string')
            canonical_url(value)
        return values


def url_pipeline(kind: str = 'logistic') -> Pipeline:
    if kind=='char_tfidf':
        return Pipeline([('validate',URLStringValidator()),
            ('tfidf',TfidfVectorizer(analyzer='char',ngram_range=(3,5),max_features=60000,
                min_df=2,max_df=0.995,sublinear_tf=True,dtype=np.float32)),
            ('classifier',LogisticRegression(C=2.0,solver='liblinear',class_weight='balanced',
                                             max_iter=300,tol=1e-3,random_state=42))])
    estimator = (LogisticRegression(C=1.0,class_weight='balanced',max_iter=400,random_state=42)
                 if kind=='logistic' else HistGradientBoostingClassifier(max_iter=140,max_leaf_nodes=15,
                     learning_rate=0.1,l2_regularization=1.0,class_weight='balanced',random_state=42)
                 if kind=='hist_gradient_boosting' else None)
    if estimator is None:
        raise ValueError('Unknown URL candidate')
    steps = [('features',URLFeatures()),('vectorizer',DictVectorizer(sparse=False,dtype=np.float32))]
    if kind=='logistic':
        steps.append(('scale',StandardScaler()))
    return Pipeline(steps+[('classifier',estimator)])


def text_pipeline(kind: str = 'word_char') -> Pipeline:
    word = TfidfVectorizer(ngram_range=(1,2),max_features=30000,min_df=2,max_df=0.995,
                           sublinear_tf=True,dtype=np.float32)
    if kind=='word_char':
        char = TfidfVectorizer(analyzer='char',ngram_range=(3,5),max_features=50000,min_df=3,
                              max_df=0.995,sublinear_tf=True,dtype=np.float32)
        vectorizer = FeatureUnion([('word',word),('char',char)])
    elif kind=='word':
        vectorizer = word
    else:
        raise ValueError('Unknown text candidate')
    return Pipeline([('tfidf',vectorizer),('classifier',LogisticRegression(C=2.0,
        class_weight='balanced',max_iter=300,tol=1e-3,random_state=42))])
