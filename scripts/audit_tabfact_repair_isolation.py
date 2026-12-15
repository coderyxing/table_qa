"""用官方固定版本对冻结 TabFact 训练题作完整开发集和测试集查重。"""

import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
from zipfile import ZipFile

from scripts.prepare_role_train_sources import identity
from tableqa.data import digest, read_jsonl
from tableqa.domain_supervision import approve


COMMIT = '948b5560e2f7f8c9139bd91c7f093346a2bb56a8'
PREFIX = f'Table-Fact-Checking-{COMMIT}/'
SPLITS = {'val': (1696, 12792), 'test': (1695, 12779)}
FIELDS = ('sample_id', 'table_id', 'structure', 'cell_bag')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def raw_table(bundle, tid):
    require(tid == Path(tid).name and tid.endswith('.csv'), f'Unexpected table ID {tid}')
    raw = bundle.read(PREFIX + 'data/all_csv/' + tid).decode('utf-8')
    cells = list(csv.reader(io.StringIO(raw, newline=''), delimiter='#'))
    require(bool(cells), f'Missing header {tid}')
    # 与训练来源查重使用相同解析方式，保留官方原始字符串及空值。
    return {'headers': cells[0], 'rows': cells[1:]}


def index_split(bundle, split):
    id_bytes = bundle.read(PREFIX + f'data/{split}_id.json')
    source_bytes = bundle.read(PREFIX + f'tokenized_data/{split}_examples.json')
    tables = json.loads(id_bytes)
    examples = json.loads(source_bytes)
    require(len(tables) == len(set(tables)) == len(examples) == SPLITS[split][0]
            and set(tables) == set(examples), f'{split} official table coverage differs')
    ids = set()
    fingerprints = {key: set() for key in FIELDS[1:]}
    for tid in tables:
        statements, labels, _ = examples[tid]
        require(len(statements) == len(labels) and len(statements) > 0, f'Invalid statement count in {tid}')
        ids.update(f'{tid}:{i}' for i in range(len(statements)))
        for key, value in identity(tid, raw_table(bundle, tid)).items():
            fingerprints[key].add(value)
    require(len(ids) == SPLITS[split][1], f'{split} official statement coverage differs')
    summary = dict(tables=len(tables), samples=len(ids),
                   table_list_sha256=hashlib.sha256(id_bytes).hexdigest(),
                   examples_sha256=hashlib.sha256(source_bytes).hexdigest())
    return dict(fingerprints, sample_id=ids), summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', required=True, type=Path)
    parser.add_argument('--archive', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    root = args.root
    frozen = root / 'prefix100-frozen-independent-replay/frozen/study'
    review = root / 'prefix100-human-review'
    pairs = list(read_jsonl(root / 'prefix100-repair-pair-bindings-20261208/pairs.jsonl'))
    samples = json.loads((frozen / 'samples.json').read_text(encoding='utf8'))
    protocol = json.loads((frozen / 'protocol.json').read_text(encoding='utf8'))
    require(digest(samples) == protocol['samples_hash'] and len(samples) == len({s['id'] for s in samples}) == 100,
            'Frozen source list differs')
    repaired = {}
    for row in pairs:
        payload = row['payload']
        require(digest(payload) == row['binding_hash'], 'Repair binding changed')
        source = payload['packet']['payload']['sample']
        require(source['id'] not in repaired and source in samples, 'Repair source differs from frozen list')
        repaired[source['id']] = payload['candidate_id']
    approved = set()
    for packet, left, right in zip(*(read_jsonl(review / name) for name in
                                     ('packets.jsonl', 'reviewer-A.jsonl', 'reviewer-B-human.jsonl')), strict=True):
        require(packet['packet_hash'] == left['packet_hash'] == right['packet_hash'], 'Review order differs')
        try:
            record = approve(packet, [left, right])
        except ValueError:
            continue
        approved.add(record['sample']['id'])
    require(len(approved) == 33 and len(repaired) == 9 and not approved.intersection(repaired), 'Unexpected source totals')
    with ZipFile(args.archive) as bundle:
        names = bundle.namelist()
        require(len(names) == len(set(names)), 'Duplicate archive members')
        train = json.loads(bundle.read(PREFIX + 'tokenized_data/train_examples.json'))
        indices, coverage = {}, {}
        for split in SPLITS:
            indices[split], coverage[split] = index_split(bundle, split)
        results = []
        for sample in samples:
            tid, sep, position = sample['id'].rpartition(':')
            require(sep and tid == sample['table_id'] and sample['dataset'] == 'tabfact'
                    and sample['split'] == 'train', 'Invalid frozen source')
            statements, labels, _ = train[tid]
            pos = int(position)
            require(0 <= pos < len(statements) and sample['question'] == statements[pos]
                    and sample['reference'] == int(labels[pos]) and sample['table'] == raw_table(bundle, tid),
                    f'Official train source differs: {sample["id"]}')
            keys = dict(identity(tid, sample['table']), sample_id=sample['id'])
            overlaps = {split: [key for key in FIELDS if keys[key] in index[key]]
                        for split, index in indices.items()}
            results.append(dict(id=sample['id'], repair=repaired.get(sample['id']),
                                baseline_approved=sample['id'] in approved, overlaps=overlaps,
                                passes=not any(overlaps.values())))
    with args.archive.open('rb') as stream:
        archive_hash = hashlib.file_digest(stream, 'sha256').hexdigest()
    summary = dict(commit=COMMIT, archive_sha256=archive_hash,
                   coverage=coverage, attempts=len(results), all_pass=sum(r['passes'] for r in results),
                   baseline_pass=sum(r['passes'] and r['baseline_approved'] for r in results),
                   repaired_pass=sum(r['passes'] and r['repair'] is not None for r in results),
                   identity_fields=FIELDS, cases=results)
    with args.output.open('x', encoding='utf8') as stream:
        json.dump(summary, stream, indent=2)
    print(json.dumps({k: v for k, v in summary.items() if k != 'cases'}))


if __name__ == '__main__':
    main()
