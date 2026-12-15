"""冻结修复链及双方判错的对照，用于后续隔离和预算检查。"""

import argparse
import hashlib
import json
from pathlib import Path

from scripts.export_repair_review import VARIANTS
from tableqa.data import digest, read_jsonl, write_jsonl
from tableqa.domain_supervision import CHECKS, verify_envelope


def indexed(path, key):
    rows = list(read_jsonl(path))
    by_key = {row[key]: row for row in rows}
    if len(rows) != len(by_key):
        raise ValueError(f'Duplicate keys in {path}')
    return by_key


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    root = args.root
    positives = root / 'prefix100-repair-human-review-20261208'
    negatives = root / 'prefix100-repair-negative-review-20261208'
    inputs = [root / 'prefix100-human-review/packets.jsonl',
              root / 'prefix100-review-repairs-v3-20261208/cases.jsonl',
              negatives / 'negative-candidates.jsonl',
              *(d / f'reviewer-{who}.jsonl' for d in (positives, negatives) for who in 'AB')]
    hashes = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
    packets = list(read_jsonl(inputs[0]))
    cases = indexed(inputs[1], 'packet_hash')
    options = indexed(inputs[2], 'negative_id')
    pa, pb = (indexed(p, 'candidate_id') for p in inputs[3:5])
    na, nb = (indexed(p, 'negative_id') for p in inputs[5:])
    if options.keys() != na.keys() or options.keys() != nb.keys() or pa.keys() != pb.keys():
        raise ValueError('Review coverage differs')
    by_candidate = {}
    for nid, option in options.items():
        checks = [na[nid], nb[nid]]
        body = {k: v for k, v in option.items() if k != 'negative_hash'}
        if any(r['negative_hash'] != digest(body) or r['reviewer_id'] != f'reviewer_{who}'
               or r['reviewer_type'] != 'human' for r, who in zip(checks, 'AB', strict=True)):
            raise ValueError(f'Negative review binding differs for {nid}')
        if option['negative_hash'] != digest(body):
            raise ValueError(f'Negative changed for {nid}')
        if all(r['negative_invalid'] is True for r in checks):
            by_candidate.setdefault(nid.split('/')[0], []).append({'negative': option, 'reviews': checks})
    bindings = []
    for cid, approved_negatives in by_candidate.items():
        q, v = map(int, cid[1:].split('-'))
        packet = packets[q - 1]
        phash = packet['packet_hash']
        if digest(packet['payload']) != phash or packet['payload']['sample']['split'] != 'train':
            raise ValueError(f'Source packet binding differs for {cid}')
        variant = VARIANTS[v - 1]
        repair = cases[phash][variant]
        chash = digest(dict(packet_hash=phash, variant=variant, candidate=repair))
        reviews = [pa[cid], pb[cid]]
        if any(r['candidate_hash'] != chash or r['packet_hash'] != phash
               or r['reviewer_id'] != f'reviewer_{who}' or r['reviewer_type'] != 'human'
               or set(r['checks']) != set(CHECKS) or any(x is not True for x in r['checks'].values())
               for r, who in zip(reviews, 'AB', strict=True)):
            raise ValueError(f'Positive review binding differs for {cid}')
        sample = packet['payload']['sample']
        verify_envelope(sample, repair['joint'])
        for item in approved_negatives:
            option = item['negative']
            if option['candidate_hash'] != chash or option['packet_hash'] != phash:
                raise ValueError(f'Negative belongs to another candidate: {cid}')
            verify_envelope(sample, option['joint'])
        payload = dict(candidate_id=cid, packet=packet, repair=repair,
                       positive_reviews=reviews, approved_negatives=approved_negatives)
        bindings.append(dict(payload=payload, binding_hash=digest(payload)))
    if {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs} != hashes:
        raise ValueError('Input files changed during binding')
    args.output.mkdir(parents=True, exist_ok=False)
    write_jsonl(args.output / 'pairs.jsonl', bindings)
    summary = dict(sources=len(bindings), negative_pairs=sum(len(r['payload']['approved_negatives']) for r in bindings),
                   input_sha256=hashes, full_isolation='pending', joint_token_budget='pending',
                   formal_training_records=0)
    (args.output / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf8')
    print(json.dumps(summary))


if __name__ == '__main__':
    main()
