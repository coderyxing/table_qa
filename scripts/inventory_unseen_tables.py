"""Count remaining validation tables against historical sample files. No answer-based selection."""
import json
from pathlib import Path

from tableqa.data import adapt, digest, read_jsonl, table_fingerprint
from tableqa.hitab import HiTabSource, fingerprints


def keys(s):
    result = {('id',s['table_id']), ('table',table_fingerprint(s['table']))}
    result.update(s.get('_source_fingerprints',{}).items())
    return result


def historical_keys(root):
    prior, sources = set(), {}
    for path in sorted(root.rglob('*.jsonl')):
        if path.parent.name == 'data' and path.parent.parent.name == 'raw' and path.name in ('dev_samples.jsonl', 'train_samples.jsonl'):
            continue
        if not path.name.endswith(('samples.jsonl', 'predictions.jsonl', 'cases.jsonl',
                                   'preparations.jsonl', 'baseline.jsonl', 'candidate.jsonl',
                                   'validation.jsonl', 'records.jsonl')):
            continue
        records = set()
        with path.open(encoding='utf-8-sig') as stream:
            for line in stream:
                if not line.strip():
                    continue
                item = json.loads(line)
                for s in (item, item.get('sample')):
                    if not isinstance(s, dict):
                        continue
                    if s.get('table_id'):
                        records.add(('id', str(s['table_id'])))
                    if s.get('id') is not None:
                        records.add(('question:' + (s.get('dataset') or '*'), str(s['id'])))
                    if (s.get('table_id') and isinstance(s.get('table'), dict)
                            and 'headers' in s['table'] and 'rows' in s['table']):
                        records.update(keys(s))
        if records:
            sources[str(path)] = digest(sorted(records))
            prior.update(records)
    return prior, sources


def select(pool, ds, train, prior):
    rows = []
    excluded = set(train) | prior
    for s in pool:
        if s['dataset'] != ds or s['split'] != 'validation':
            raise ValueError('Unexpected candidate split')
        k = keys(s)
        uid = str(s['id'])
        if ('question:' + ds, uid) in prior or ('question:*', uid) in prior:
            excluded.update(k)
        rows.append((uid, s['table_id'], k))
    distinct, ids, selected = set(), [], []
    for uid, tid, k in sorted(rows, key=lambda row: digest(['fresh-v1', ds, row[1], row[0]])):
        if not k.isdisjoint(excluded):
            continue
        ids.append(uid)
        if k.isdisjoint(distinct):
            selected.append(dict(id=uid, table_id=tid))
            distinct.update(k)
    return dict(questions=len(ids), distinct_tables=len(selected), pool_digest=digest(sorted(ids)),
                selected=selected[:100], selected_digest=digest(selected[:100]))


def inventory(root):
    prior, sources = historical_keys(root)
    ext = root/'chapter3-representation-extensions-20261112'
    wiki = root/'chapter3-accuracy-20261112/wikitq-complete'
    def wiki_split(name, split):
        return adapt('wikitq',wiki/'data'/f'random-split-1-{name}.tsv',split,wiki)
    train = set()
    for s in wiki_split('train','train'):
        train.update(keys(s))
    for ds in ('tabfact','fetaqa'):
        index = json.loads((ext/f'{ds}-train-index.json').read_text(encoding='utf8'))
        train.update(('id',v) for v in index['table_ids'])
        train.update(('table',v) for v in index['fingerprints'])
    raw = root/'hitab-extension-20261117/raw'
    training = HiTabSource(raw,'train')
    for tid in training.table_ids:
        train.add(('id','hitab:'+tid))
        train.update(fingerprints(training.raw_table(tid)).items())
    dev = HiTabSource(raw,'validation')
    counts = {}
    for ds in ('wikitq','tabfact','fetaqa','hitab'):
        if ds == 'hitab':
            pool = (dev.sample(uid) for uid in dev.records)
        elif ds == 'wikitq':
            pool = wiki_split('dev','validation')
        else:
            pool = read_jsonl(ext/f'{ds}-candidates.jsonl')
        counts[ds] = select(pool, ds, train, prior)
    return dict(counts=counts,files=sources,training_keys=digest(sorted(train)))


if __name__ == '__main__':
    report = inventory(Path('runs'))
    print(len(report['files']), {ds: v['distinct_tables'] for ds,v in report['counts'].items()})
    out = Path('runs/literature-development-20261210/fresh-v1-screened.json')
    with out.open('x', encoding='utf8') as stream:
        json.dump(report, stream, indent=2)

