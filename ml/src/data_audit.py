"""Source-aware audit and frozen partitioning of the downloaded Satark datasets.

Original files are never rewritten. Near-duplicate detection is conservative and
heuristic: exact/template grouping plus capped MinHash candidates and Jaccard.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import time
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import numpy as np
import pandas as pd

SEED = 42
SOCIAL = ('urgency', 'fear', 'authority_impersonation', 'reward_bait', 'financial_pressure')
INTENTS = ('Legitimate / Benign', 'General Spam / Telemarketing', 'UPI Fraud', 'Fake KYC',
           'Courier Scam', 'Lottery / Prize', 'Loan Scam', 'Telegram Job', 'Bank Account Freeze',
           'Electricity Disconnection', 'OTP / Credential Theft', 'Traffic e-Challan')
CSV_LIMIT = 100_000_000
csv.field_size_limit(CSV_LIMIT)


def digest(value: str) -> str:
    return hashlib.sha256(value.encode('utf-8')).hexdigest()


def file_digest(path: Path) -> str:
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def normalized_text(text: str) -> str:
    return ' '.join(unicodedata.normalize('NFKC', text).casefold().split())


def template_text(text: str) -> str:
    text = normalized_text(text)
    text = re.sub(r'(?:https?://|www\.)[^\s<>]+', ' <url> ', text)
    text = re.sub(r'\b[\w.+-]+@[\w.-]+\b', ' <address> ', text)
    text = re.sub(r'\d+(?:[.,:/-]\d+)*', ' <number> ', text)
    return ' '.join(re.sub(r'[^\w<>]+', ' ', text, flags=re.UNICODE).split())


def canonical_url(value: str) -> str:
    """Lowercase scheme/host only; preserve path/query case and query order."""
    value = value.strip()
    if not value:
        raise ValueError('empty URL')
    parsed = urlsplit(value if '://' in value else 'http://' + value)
    if not parsed.hostname or parsed.scheme.lower() not in ('http', 'https'):
        raise ValueError('unsupported/missing HTTP hostname')
    host = parsed.hostname.encode('idna').decode('ascii').lower().rstrip('.')
    if ':' in host:
        host = '['+host+']'
    port = parsed.port
    if port and not ((parsed.scheme.lower() == 'http' and port == 80)
                     or (parsed.scheme.lower() == 'https' and port == 443)):
        host += ':' + str(port)
    credentials = parsed.netloc.rsplit('@', 1)[0] + '@' if '@' in parsed.netloc else ''
    return urlunsplit((parsed.scheme.lower(), credentials+host, parsed.path or '/', parsed.query, ''))


def fold_for_group(group: str) -> str:
    number = int(digest('split-42:' + group)[:12], 16) % 100
    return 'test' if number < 10 else 'val' if number < 20 else 'train'


def _record(path: Path, root: Path, row_number: int, text: str, source: str,
            task: str, label: str, **metadata) -> dict:
    relative = path.relative_to(root).as_posix()
    return dict(record_id=digest(relative+':'+str(row_number)), text=text,
                source=source, task=task, label=label, source_file=relative,
                source_row=row_number, language='unknown', origin='unknown',
                original_split='', intent='', **metadata)


def audit_sources(resource_root: str | Path) -> dict:
    """Parse every training-data file; retain rejection metadata without body logs."""
    root = Path(resource_root).resolve(strict=True)
    source_reports, rejected, text_records, url_records = [], [], [], []
    paths = sorted(p for p in (root/'datasets').rglob('*') if p.is_file() and
                   (p.suffix.lower() in ('.csv', '.json', '.jsonl') or p.name == 'SMSSpamCollection'))
    for path in paths:
        source = path.stem
        report = dict(path=path.relative_to(root).as_posix(), bytes=path.stat().st_size,
                      sha256=file_digest(path), parsed=0, accepted=0, rejected=0,
                      labels=Counter(), columns=[])

        def reject(n, reason, fields=None):
            report['rejected'] += 1
            rejected.append(dict(source_file=report['path'], source_row=n, reason=reason,
                                 row_fingerprint=digest(json.dumps(fields, ensure_ascii=True)) if fields else ''))

        if path.suffix == '.jsonl':
            split = path.stem
            with path.open(encoding='utf-8-sig') as stream:
                for n, line in enumerate(stream, 1):
                    if not line.strip():
                        continue
                    report['parsed'] += 1
                    try:
                        item = json.loads(line)
                        report['columns'] = list(item)
                        intent = item['head2_scam_intent']
                        text = item['text']
                        if intent not in INTENTS or not isinstance(text, str) or not normalized_text(text):
                            raise ValueError('invalid intent/empty text')
                        flags = {f'social_{key}': int(item['head1_social_engineering'][key]) for key in SOCIAL}
                        if any(v not in (0, 1) for v in flags.values()):
                            raise ValueError('nonbinary social annotation')
                        label = 'benign' if intent == INTENTS[0] else 'spam' if intent == INTENTS[1] else 'scam'
                        rec = _record(path, root, n, text, str(item['source_dataset']), 'message', label)
                        rec.update(flags, original_split=split, language=str(item['language']), intent=intent,
                                   origin='synthetic' if 'synthetic' in str(item['source_dataset']).lower() else 'unknown',
                                   raw_label=str(item['is_scam']))
                        text_records.append(rec)
                        report['labels'][label] += 1
                        report['accepted'] += 1
                    except (ValueError, KeyError, TypeError) as exc:
                        reject(n, f'invalid_json_record:{type(exc).__name__}')
        elif path.suffix == '.json':
            with path.open(encoding='utf-8-sig') as stream:
                data = json.load(stream)
            report['columns'] = ['text', 'label']
            for n, item in enumerate(data['rows'], 1):
                report['parsed'] += 1
                if item.get('label') not in (0, 1) or not normalized_text(item.get('text', '')):
                    reject(n, 'invalid_label_or_empty_text')
                    continue
                label = 'benign' if item['label'] == 0 else 'source_scam'
                text_records.append(_record(path, root, n, item['text'], 'Hinglish_augmentation',
                                            'auxiliary', label, raw_label=str(item['label'])))
                report['labels'][label] += 1
                report['accepted'] += 1
        elif path.name == 'SMSSpamCollection':
            report['columns'] = ['label', 'text']
            with path.open(encoding='utf-8-sig') as stream:
                for n, line in enumerate(stream, 1):
                    if not line.strip():
                        continue
                    report['parsed'] += 1
                    fields = line.rstrip('\r\n').split('\t', 1)
                    if len(fields) != 2 or fields[0] not in ('ham', 'spam') or not normalized_text(fields[1]):
                        reject(n, 'invalid_sms_record')
                        continue
                    label = 'benign' if fields[0] == 'ham' else 'spam'
                    text_records.append(_record(path, root, n, fields[1], 'UCI_SMS_auxiliary',
                                                'auxiliary', label, raw_label=fields[0]))
                    report['labels'][label] += 1
                    report['accepted'] += 1
        else:
            with path.open(encoding='utf-8-sig', newline='') as stream:
                reader = csv.reader(stream)
                header = next(reader)
                report['columns'] = header
                for n, fields in enumerate(reader, 2):
                    report['parsed'] += 1
                    if len(fields) != len(header):
                        reject(n, f'column_count:{len(fields)}_expected:{len(header)}', fields)
                        continue
                    item = dict(zip(header, fields))
                    if 'url' in item or 'URL' in item:
                        raw = item.get('URL', item.get('url', ''))
                        label_raw = item.get('label', item.get('type', item.get('Type', '')))
                        if path.name.startswith('PhiUSIIL'):
                            labels = {'0': 'phishing', '1': 'benign'}
                            source = 'PhiUSIIL'
                        else:
                            labels = {'phishing': 'phishing', 'legitimate': 'benign'}
                            source = 'Mendeley_mixed' if path.name == 'URL dataset.csv' else 'Mendeley_phishing_only'
                        label = labels.get(label_raw.lower())
                        if label is None:
                            reject(n, 'unknown_url_label')
                            continue
                        try:
                            canonical = canonical_url(raw)
                        except (ValueError, UnicodeError):
                            reject(n, 'invalid_http_url')
                            continue
                        rec = _record(path, root, n, raw, source, 'url', label, raw_label=label_raw)
                        rec['canonical_url'] = canonical
                        url_records.append(rec)
                    elif 'scam_category' in item:
                        if item.get('label') not in ('0', '1') or not normalized_text(item.get('text', '')):
                            reject(n, 'invalid_transcript_label_or_text')
                            continue
                        label = 'benign' if item['label'] == '0' else 'scam'
                        rec = _record(path, root, n, item['text'], 'Indian_transcript', 'transcript', label,
                                      raw_label=item['label'])
                        rec.update(intent=item['scam_category'], language=item.get('language_style', 'unknown'))
                        text_records.append(rec)
                    else:
                        if item.get('label') not in ('0', '1'):
                            reject(n, 'unknown_email_label', fields)
                            continue
                        body = item.get('body', '').strip()
                        if not normalized_text(body):
                            reject(n, 'empty_email_body')
                            continue
                        label = 'ham' if item['label'] == '0' else 'unwanted'
                        rec = _record(path, root, n, 'Subject: '+item.get('subject', '')+'\n\n'+body,
                                      path.stem, 'email', label, raw_label=item['label'])
                        rec['body_fingerprint'] = digest(normalized_text(body))
                        text_records.append(rec)
                    report['labels'][label] += 1
                    report['accepted'] += 1
        report['labels'] = dict(report['labels'])
        source_reports.append(report)
        print(f"Parsed {report['path']}: {report['accepted']} accepted, {report['rejected']} quarantined", flush=True)
    return {'root': root, 'text': pd.DataFrame(text_records), 'url': pd.DataFrame(url_records),
            'sources': source_reports, 'rejected': rejected}


class DisjointSets:
    def __init__(self, n: int):
        self.parents = list(range(n))

    def find(self, x: int) -> int:
        while self.parents[x] != x:
            self.parents[x] = self.parents[self.parents[x]]
            x = self.parents[x]
        return x

    def union(self, a: int, b: int):
        a, b = self.find(a), self.find(b)
        if a != b:
            self.parents[max(a, b)] = min(a, b)


def shingle_set(text: str) -> set[str]:
    words = text.split()
    if len(words) > 640:
        words = words[:512] + words[-128:]
    return {' '.join(words[i:i+3]) for i in range(len(words)-2)} if len(words) >= 3 else {text}


def group_text_records(frame: pd.DataFrame, *, near_duplicates: bool = True) -> tuple[pd.DataFrame, dict]:
    frame = frame.copy().reset_index(drop=True)
    frame['exact_hash'] = frame.text.map(lambda x: digest(normalized_text(x)))
    # Body-only hashing catches same emails with changing subjects across corpora.
    frame['template'] = frame.text.map(template_text)
    nodes = sorted(set(frame.template))
    node_ids = {text: i for i, text in enumerate(nodes)}
    sets = DisjointSets(len(nodes))
    body_seen, exact_seen = {}, {}
    for row in frame.itertuples():
        node = node_ids[row.template]
        if row.exact_hash in exact_seen:
            sets.union(node, exact_seen[row.exact_hash])
        exact_seen[row.exact_hash] = node
        body_hash = getattr(row, 'body_fingerprint', None)
        if isinstance(body_hash, str) and body_hash:
            if body_hash in body_seen:
                sets.union(node, body_seen[body_hash])
            body_seen[body_hash] = node
    near_links, overfull_buckets = 0, 0
    if near_duplicates:
        buckets = defaultdict(list)
        salts = [int(digest('minhash-42-'+str(i))[:16], 16) for i in range(8)]
        for i, text in enumerate(nodes):
            shingles = shingle_set(text)
            if len(text.split()) < 8:
                continue
            hashes = [int.from_bytes(hashlib.blake2b(s.encode(), digest_size=8).digest(), 'little') for s in shingles]
            signature = [min(h ^ salt for h in hashes) for salt in salts]
            keys = [(band, signature[2*band], signature[2*band+1]) for band in range(4)]
            candidates = set()
            for key in keys:
                candidates.update(buckets[key])
            for j in sorted(candidates):
                if sets.find(i) == sets.find(j):
                    continue
                other = shingle_set(nodes[j])
                if len(shingles & other) / max(1, len(shingles | other)) >= 0.9:
                    sets.union(i, j)
                    near_links += 1
            for key in keys:
                if len(buckets[key]) < 128:
                    buckets[key].append(i)
                else:
                    overfull_buckets += 1
            if i and i % 20000 == 0:
                print(f'Grouped {i}/{len(nodes)} text templates; {near_links} near links', flush=True)
    ids = {text: 'text:'+digest(nodes[sets.find(i)]) for text, i in node_ids.items()}
    frame['group_id'] = frame.template.map(ids)
    frame.drop(columns='template', inplace=True)
    exact_split = frame[frame.task == 'message'].groupby('exact_hash').original_split.nunique()
    report = dict(records=len(frame), unique_exact=int(frame.exact_hash.nunique()),
                  template_nodes=len(nodes), groups=int(frame.group_id.nunique()),
                  detected_near_links=near_links, bucket_overflow_events=overfull_buckets,
                  published_message_exact_hashes_crossing_splits=int((exact_split > 1).sum()),
                  limitations=['Near-duplicate grouping is heuristic, not proof of semantic independence.',
                    'MinHash uses 8 XOR signatures/4 bands and Jaccard >=0.90; candidate buckets capped at 128.',
                    'Long-text near matching samples first 512 and last 128 tokens; exact/body hashes use full content.'])
    return frame, report


def assign_text_partitions(frame: pd.DataFrame) -> pd.DataFrame:
    frame = frame.copy()
    precedence = {'train': 0, 'val': 1, 'test': 2, 'external': 3}
    protected = {}
    for row in frame.itertuples():
        role = 'external' if row.task == 'email' and row.source == 'SpamAssasin' else row.original_split if row.task == 'message' else ''
        if role in precedence and precedence[role] > precedence.get(protected.get(row.group_id), -1):
            protected[row.group_id] = role
    frame['partition'] = frame.group_id.map(lambda g: protected.get(g, fold_for_group(g)))
    return frame


def clean_task(frame: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    targets = ['label']
    if len(frame) and frame.task.iloc[0] in ('message', 'transcript'):
        targets.append('intent')
    if len(frame) and frame.task.iloc[0] == 'message':
        targets.extend('social_'+key for key in SOCIAL)
    target_counts = frame.groupby('exact_hash')[targets].nunique()
    conflict_hashes = set(target_counts.index[(target_counts > 1).any(axis=1)])
    conflict_rows = frame.exact_hash.isin(conflict_hashes)
    clean = frame[~conflict_rows].sort_values('record_id').drop_duplicates('exact_hash').copy()
    return clean.reset_index(drop=True), {'input_rows': len(frame), 'audited_targets': targets,
        'conflicting_hashes': len(conflict_hashes),
        'conflicting_rows_removed': int(conflict_rows.sum()),
        'duplicate_rows_removed': int((~conflict_rows).sum()-len(clean)), 'retained_rows': len(clean)}


def _task_summary(frame: pd.DataFrame) -> dict:
    return {'rows': len(frame), 'groups': int(frame.group_id.nunique()),
            'partitions': {str(p): {str(k): int(v) for k,v in sub.label.value_counts().items()}
                           for p,sub in frame.groupby('partition')},
            'sources': {str(k): int(v) for k,v in frame.source.value_counts().items()}}


def assert_group_disjoint(frame: pd.DataFrame):
    if frame.groupby('group_id').partition.nunique().max() > 1:
        raise AssertionError('Detected group crosses partitions')
    if frame.groupby('exact_hash').partition.nunique().max() > 1:
        raise AssertionError('Detected exact duplicate crosses partitions')


def prepare_and_save(audit: dict, version: str) -> dict:
    """Save immutable task data and record-level partition manifests for this run."""
    import tldextract
    root = audit['root']
    processed, splits = root/'processed'/version, root/'splits'/version
    if processed.exists() or splits.exists():
        raise FileExistsError('Refusing to overwrite an existing data version')
    texts, grouping = group_text_records(audit['text'])
    texts = assign_text_partitions(texts)
    tasks, cleaning = {}, {}
    for task in ('message','transcript','email'):
        selected = texts[texts.task == task].copy()
        if task == 'email':
            selected = selected[~selected.source.isin(['Nazario_5','Nigerian_5'])]
        selected, report = clean_task(selected)
        tasks[task], cleaning[task] = selected, report
        assert_group_disjoint(selected)
    auxiliary = texts[texts.task == 'auxiliary'].copy()
    audit_auxiliary = {'rows': len(auxiliary),
        'exact_overlap_with_message': int(auxiliary.exact_hash.isin(set(tasks['message'].exact_hash)).sum()),
        'group_overlap_with_message': int(auxiliary.group_id.isin(set(tasks['message'].group_id)).sum()),
        'decision': 'Retained as audit-only data; not added to supervised training or claimed as independent testing.'}
    extract = tldextract.TLDExtract(suffix_list_urls=((root/'threat_intel/public_suffix/public_suffix_list.dat').as_uri(),),
                                   cache_dir=False, fallback_to_snapshot=False, include_psl_private_domains=True)
    urls = audit['url'].copy()
    def domain(value):
        host = urlsplit(value).hostname or ''
        result = extract(host)
        return '.'.join(p for p in (result.domain, result.suffix) if p) or host
    urls['domain'] = urls.canonical_url.map(domain)
    urls['group_id'] = 'domain:' + urls.domain
    urls['exact_hash'] = urls.canonical_url.map(digest)
    phi = urls[urls.source == 'PhiUSIIL'].copy()
    phi, cleaning['url'] = clean_task(phi)
    phi['partition'] = phi.group_id.map(fold_for_group)
    domains = set(phi.domain)
    mixed = urls[urls.source == 'Mendeley_mixed'].copy()
    mixed, external_cleaning = clean_task(mixed)
    overlap = mixed.domain.isin(domains)
    external_cleaning['domain_overlap_excluded'] = int(overlap.sum())
    mixed = mixed[~overlap].copy()
    mixed['partition'] = 'external'
    stress = urls[urls.source == 'Mendeley_phishing_only'].copy()
    stress, stress_cleaning = clean_task(stress)
    known_domains = domains | set(mixed.domain)
    overlap = stress.domain.isin(known_domains)
    stress_cleaning['domain_overlap_excluded'] = int(overlap.sum())
    stress = stress[~overlap].copy()
    stress['partition'] = 'external_phishing'
    tasks['url'] = pd.concat([phi,mixed,stress], ignore_index=True)
    assert_group_disjoint(tasks['url'])
    # Cross-task text partitions must agree as well, not only each dataset alone.
    assert_group_disjoint(pd.concat([tasks[t] for t in ('message','transcript','email')], ignore_index=True))
    processed.mkdir(parents=True)
    splits.mkdir(parents=True)
    manifest = dict(version=version, created_at_utc=datetime.now(timezone.utc).isoformat(),
                    seed=SEED, source_reports=audit['sources'], rejected_rows=len(audit['rejected']),
                    grouping=grouping, cleaning=cleaning, auxiliary=audit_auxiliary,
                    external_url_cleaning=external_cleaning, stress_url_cleaning=stress_cleaning,
                    task_summaries={}, payloads={},
                    split_policy='Global text-group holdout priority: SpamAssasin external > published ScamShield test > val > train; otherwise deterministic hash 80/10/10. URLs use domain hash 80/10/10, external domains excluded from development domains.',
                    email_target='ham vs source-labelled unwanted (spam/phishing mixed); not a calibrated financial-fraud target.',
                    source_terms_note='Publisher record/corpus licenses must be retained; email underlying-corpus terms not independently certified here.')
    for task, frame in tasks.items():
        frame = frame.sort_values('record_id').reset_index(drop=True)
        path = processed/f'{task}.parquet'
        frame.drop(columns='body_fingerprint', errors='ignore').to_parquet(path, index=False)
        split_path = splits/f'{task}_splits.csv'
        frame[['record_id','source','source_file','source_row','group_id','exact_hash','partition','label']].to_csv(split_path,index=False)
        manifest['task_summaries'][task] = _task_summary(frame)
        manifest['payloads'][task] = {'path': str(path), 'sha256': file_digest(path),
                                     'split_path': str(split_path), 'split_sha256': file_digest(split_path)}
    pd.DataFrame(audit['rejected']).to_csv(processed/'quarantine.csv',index=False)
    manifest['payloads']['quarantine'] = {'path': str(processed/'quarantine.csv'),
                                          'sha256': file_digest(processed/'quarantine.csv')}
    auxiliary.drop(columns='body_fingerprint', errors='ignore').to_parquet(processed/'auxiliary_audit_only.parquet',index=False)
    (processed/'audit_manifest.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False),encoding='utf-8')
    # Pointer is a generated output, while version directories are never overwritten.
    pointer = dict(version=version, manifest=str(processed/'audit_manifest.json'),
                   manifest_sha256=file_digest(processed/'audit_manifest.json'))
    (root/'processed/LATEST.json').write_text(json.dumps(pointer,indent=2),encoding='utf-8')
    return manifest


def verify_saved_version(resource_root: str | Path, version: str) -> dict:
    root = Path(resource_root)
    manifest = json.loads((root/'processed'/version/'audit_manifest.json').read_text(encoding='utf-8'))
    verified = {}
    frames = []
    for task in ('url','message','email','transcript'):
        payload = manifest['payloads'][task]
        assert file_digest(Path(payload['path'])) == payload['sha256']
        assert file_digest(Path(payload['split_path'])) == payload['split_sha256']
        frame = pd.read_parquet(payload['path'])
        assert_group_disjoint(frame)
        assert frame.record_id.is_unique and frame.exact_hash.is_unique
        assert not frame.text.isna().any() and frame.text.map(lambda t: bool(normalized_text(t))).all()
        assert set(frame.partition) <= {'train','val','test','external','external_phishing'}
        train_labels = set(frame[frame.partition == 'train'].label)
        assert len(train_labels) >= 2, f'{task}: fewer than two training classes'
        verified[task] = {'rows':len(frame),'groups':int(frame.group_id.nunique()),'training_labels':sorted(train_labels),
                          'disjoint_detected_groups':True,'payload_and_split_hashes_match':True}
        if task != 'url':
            frames.append(frame)
    assert_group_disjoint(pd.concat(frames,ignore_index=True))
    for source in manifest['source_reports']:
        assert file_digest(root/source['path']) == source['sha256'], 'Original source changed'
    return {'version':version,'tasks':verified,'original_source_hashes_unchanged':True,
            'cross_task_text_groups_disjoint':True}
