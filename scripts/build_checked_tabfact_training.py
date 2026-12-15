"""冻结五组 TabFact 训练记录，并通过训练入口的实际数据预检。"""

import argparse
import json
from pathlib import Path
from zipfile import ZipFile

from scripts.audit_tabfact_repair_isolation import PREFIX, SPLITS, index_split, raw_table
from scripts.index_checked_tabfact_sources import BATCHES, sha
from scripts.prepare_role_train_sources import identity
from scripts.run_accuracy_study import cfg
from scripts.run_domain_supervision import source_manifest
from tableqa.data import digest, read_jsonl, write_jsonl
from tableqa.domain_codec import VERSION
from tableqa.domain_supervision import GROUPS, METHOD, IsolationIndex, build_record
from tableqa.domain_supplemental import build_supplemental_record
from tableqa.domain_training import common_sources, prepare_data


def load(path):
    return json.loads(path.read_text(encoding='utf8'))


def by(path, field):
    rows = list(read_jsonl(path))
    result = {row[field]: row for row in rows}
    if len(rows) != len(result):
        raise ValueError(f'Duplicate {field} in {path}')
    return result


def registry(archive, isolation):
    if sha(archive) != isolation['archive_sha256']:
        raise ValueError('Official archive SHA differs')
    output = []
    with ZipFile(archive) as bundle:
        train_bytes = bundle.read(PREFIX + 'tokenized_data/train_examples.json')
        import hashlib
        train_hash = hashlib.sha256(train_bytes).hexdigest()
        for split in SPLITS:
            _, stats = index_split(bundle, split)
            if stats != isolation['coverage'][split]:
                raise ValueError('Held-out split coverage changed')
            examples = json.loads(bundle.read(PREFIX + f'tokenized_data/{split}_examples.json'))
            for tid, (statements, _, _) in examples.items():
                fields = identity(tid, raw_table(bundle, tid))
                output.extend(dict(dataset='tabfact', id=f'{tid}:{i}', **fields) for i in range(len(statements)))
    return output, train_hash


def record_builder(root, isolation):
    """逐批复原当时审核过的对象，避免把旧标签转给新链。"""
    original_dir = root / 'prefix100-human-review'
    packets = by(original_dir / 'packets.jsonl', 'packet_hash')
    original_reviews = [by(original_dir / name, 'packet_hash') for name in ('reviewer-A.jsonl', 'reviewer-B-human.jsonl')]
    pair_rows = [{ } if i == 1 else by(root / batch / 'pairs.jsonl', 'binding_hash') for i, batch in enumerate(BATCHES)]
    v3_cases = by(root / 'prefix100-review-repairs-v3-20261208/cases.jsonl', 'packet_hash')
    v3 = root / 'prefix100-repair-human-review-20261208'
    pos_reviews = [by(v3 / f'reviewer-{who}.jsonl', 'candidate_id') for who in 'AB']
    followup = root / BATCHES[1]
    follow_neg = by(followup / 'negative-candidates.jsonl', 'negative_hash')
    follow_reviews = [by(followup / f'reviewer-{who}.jsonl', 'negative_hash') for who in 'AB']
    first_budget = {v['binding_hash']: v for v in load(root / BATCHES[0] / 'budget-preflight.json')['cases']}

    def make(row, group):
        phash = row['packet_hash']
        packet = packets[phash]
        item = row['preflight']
        batch = BATCHES.index(row['batch'])
        if packet['payload']['sample']['id'] != row['source']:
            raise ValueError('Indexed packet location differs')
        if batch == 0 and item['kind'] == 'original':
            record = build_record(packet, [r[phash] for r in original_reviews], cfg(), group, isolation, wire_format=VERSION)
            if record['negative_hash'] != item['negative_hash']:
                raise ValueError('Original chosen negative differs from prior preflight')
            return record
        if batch == 1:
            nhash = item['negative_hash']
            cid = item['candidate']
            payload = dict(packet=packet, candidate_id=cid, negative=follow_neg[nhash],
                           positive_reviews=[v[cid] for v in pos_reviews], negative_reviews=[v[nhash] for v in follow_reviews])
        else:
            key = item['binding_hash']
            archived = pair_rows[batch][key]
            payload = dict(archived['payload'])
            if digest(payload) != key:
                raise ValueError('Archived pair fingerprint differs')
            if batch == 0:
                checked = first_budget[key]['negatives']
                options = sorted((item for item in payload.pop('approved_negatives')
                                  if all(v['fits'] for v in checked[item['negative']['negative_id']].values())),
                                 key=lambda item: item['negative']['negative_id'])
                payload.update(negative=options[0]['negative'], negative_reviews=options[0]['reviews'])
            elif payload['negative']['negative_hash'] != item['negative_hash']:
                raise ValueError('Selected negative differs from prior preflight')
        if payload['packet'] != packet:
            raise ValueError('Pair packet does not match indexed packet')
        if batch in (0, 1):
            cid = payload['candidate_id']
            variant = ('comparison_evidence_candidate', 'retained_rows_candidate')[int(cid.rsplit('-', 1)[1]) - 1]
            repair = v3_cases[phash][variant]
            if batch == 0 and payload['repair'] != repair:
                raise ValueError('Archived repair differs from frozen case')
            payload.update(kind='repair-v3', repair=repair, variant=variant)
        else:
            payload['kind'] = 'original' if batch == 3 else 'repair-r4-r5'
        bundle = dict(payload=payload, binding_hash=digest(payload))
        return build_supplemental_record(bundle, cfg(), group, isolation, wire_format=VERSION)

    return make


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ('root', 'output', 'config', 'archive', 'tokenizer'):
        parser.add_argument('--' + flag, required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error('Output already exists')
    root = args.root
    index = root / 'prefix100-combined-source-index-20261208'
    metadata = load(index / 'summary.json')
    if any(sha(Path(path)) != expected for path, expected in metadata['input_sha256'].items()):
        raise ValueError('Indexed input files changed')
    sources = list(read_jsonl(index / 'sources.jsonl'))
    if len(sources) != len({v['source'] for v in sources}) or len(sources) != metadata['distinct_sources']:
        raise ValueError('Source index coverage differs')
    config = load(args.config)
    if config['method'] != METHOD or config['domain_wire_format'] != VERSION or config['pilot_attempts'] != metadata['attempts']:
        raise ValueError('Unexpected frozen training config')
    proof = load(root / BATCHES[0] / 'official-tabfact-isolation.json')
    held_out, official_train_sha = registry(args.archive, proof)
    blocked = IsolationIndex(held_out)
    build = record_builder(root, blocked)
    matrix = {group: [build(row, group) for row in sources] for group in GROUPS}
    from transformers import AutoTokenizer
    protocol = load(root / 'prefix100-frozen-independent-replay/frozen/study/protocol.json')
    hashes = {name: sha(args.tokenizer / name) for name in ('tokenizer.json', 'tokenizer_config.json', 'vocab.json', 'merges.txt')}
    if any(value != protocol['model_files']['qa'][name] for name, value in hashes.items()):
        raise ValueError('Original tokenizer files differ')
    tokenizer = AutoTokenizer.from_pretrained(args.tokenizer, local_files_only=True)
    filtered, common = common_sources(matrix, cfg(), tokenizer, blocked, metadata['attempts'])
    if not common['common_source_gate_passed'] or common['common_fit_sources'] != len(sources):
        raise ValueError(f'Common training budget differs: {common}')
    stats = {g: prepare_data(filtered[g], cfg(), tokenizer, blocked, seed=config['seed'],
                             supervised_token_budget=config.get('target_supervised_tokens'))[1] for g in GROUPS}
    out = args.output
    out.mkdir(parents=True, exist_ok=False)
    for group, records in filtered.items():
        write_jsonl(out / f'{group}.jsonl', records)
    write_jsonl(out / 'held-out.jsonl', held_out)
    (out / 'config.json').write_bytes(args.config.read_bytes())
    final = dict(method=METHOD, attempts=metadata['attempts'], approved_pairs=len(sources), training_ready=True,
                 official_source_corpus_sha256=official_train_sha, domain_wire_format=VERSION,
                 records_sha256={g: sha(out / f'{g}.jsonl') for g in GROUPS}, blocked_sha256=sha(out / 'held-out.jsonl'),
                 config_sha256=sha(out / 'config.json'), source_manifest=source_manifest(),
                 tokenizer_sha256=hashes, default_changed=False, formal_test=False)
    (out / 'protocol.json').write_text(json.dumps(final, indent=2)+'\n', encoding='utf8')
    report = dict(common_sources=common, groups=stats, training_started=False, model_loaded=False)
    (out / 'training-data-preflight.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf8')
    print(json.dumps(dict(sources=len(sources), groups=len(GROUPS), common=common['common_fit_sources'])))


if __name__ == '__main__':
    main()
