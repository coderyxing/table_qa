"""Count remaining validation tables against historical sample files. No answer-based selection."""
import json
from pathlib import Path

from tableqa.data import adapt, digest, read_jsonl, table_fingerprint
from tableqa.hitab import HiTabSource, fingerprints


def keys(s):
    result = {('id',s['table_id']), ('table',table_fingerprint(s['table']))}
    result.update(s.get('_source_fingerprints',{}).items())
    return result


def inventory(root):
    prior, sources = set(), {}
    for path in sorted(root.rglob('*samples.jsonl')):
        if path.name not in {'samples.jsonl','evaluation-samples.jsonl','source-samples.jsonl'}:
            continue
        records = set()
        with path.open(encoding='utf-8-sig') as stream:
            for line in stream:
                if not line.strip():
                    continue
                s = json.loads(line)
                if (s.get('split') in ('validation','dev') and s.get('table_id')
                        and isinstance(s.get('table'),dict) and 'headers' in s['table']):
                    records.update(keys(s))
        if records:
            sources[str(path)] = digest(sorted(records))
            prior.update(records)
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
        ids, eligible, distinct = [], [], set()
        for s in pool:
            if s['dataset'] != ds or s['split'] != 'validation':
                raise ValueError('Unexpected candidate split')
            k = keys(s)
            if not k.isdisjoint(train) or not k.isdisjoint(prior):
                continue
            ids.append(s['id'])
            if k.isdisjoint(distinct):
                eligible.append(s['table_id'])
                distinct.update(k)
        counts[ds] = dict(questions=len(ids),distinct_tables=len(eligible),pool_digest=digest(sorted(ids)))
    return dict(counts=counts,files=sources,training_keys=digest(sorted(train)))


if __name__ == '__main__':
    report = inventory(Path('runs'))
    print(len(report['files']),report['counts'])
    out = Path('runs/literature-development-20261210/unseen-inventory.json')
    out.write_text(json.dumps(report,indent=2),encoding='utf8')
