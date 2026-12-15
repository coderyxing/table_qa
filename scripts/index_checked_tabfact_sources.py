"""合并已通过预检的 TabFact 来源，保留后续重建训练记录所需的定位。"""

import argparse
import hashlib
import json
from pathlib import Path

from tableqa.data import digest, read_jsonl, write_jsonl


BATCHES = ('prefix100-repair-pair-bindings-20261208',
           'prefix100-repair-negative-followup-v2-20261208',
           'prefix100-next-tabfact-negatives-20261208',
           'prefix100-original-negative-followup-20261208',
           'prefix100-r5-tabfact-negatives-20261208')


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    root = args.root
    frozen = root / 'prefix100-frozen-independent-replay/frozen/study'
    samples = json.loads((frozen / 'samples.json').read_text(encoding='utf8'))
    protocol = json.loads((frozen / 'protocol.json').read_text(encoding='utf8'))
    source_ids = {s['id'] for s in samples if s['dataset'] == 'tabfact' and s['split'] == 'train'}
    if len(samples) != 100 or len(source_ids) != 100 or digest(samples) != protocol['samples_hash']:
        raise ValueError('Frozen sample set differs')
    isolation_path = root / BATCHES[0] / 'official-tabfact-isolation.json'
    isolation = json.loads(isolation_path.read_text(encoding='utf8'))
    cleared = {r['id'] for r in isolation['cases'] if r['passes'] is True}
    packet_path = root / 'prefix100-human-review/packets.jsonl'
    packets = {p['payload']['sample']['id']: p for p in read_jsonl(packet_path)}
    inputs = [isolation_path, packet_path, frozen / 'samples.json', frozen / 'protocol.json']
    seen, rows = set(), []
    for index, batch in enumerate(BATCHES):
        report_path = root / batch / 'joint-preflight.json'
        inputs.append(report_path)
        report = json.loads(report_path.read_text(encoding='utf8'))
        candidates = report['sources'] if index == 0 else [r for r in report['cases'] if r['fits'] is True]
        expected = report['screened_sources'] if index == 0 else report['total']
        bound = {}
        bindings_path = root / batch / 'pairs.jsonl'
        if bindings_path.exists():
            inputs.append(bindings_path)
            for item in read_jsonl(bindings_path):
                key, value = item['binding_hash'], item['payload']
                if digest(value) != key or key in bound:
                    raise ValueError(f'Invalid pair binding: {batch}')
                bound[key] = value
        for record in candidates:
            sid = record['source']
            if sid in seen or sid not in source_ids or sid not in cleared:
                raise ValueError(f'Repeated or uncleared source: {sid}')
            packet = packets[sid]
            phash = packet['packet_hash']
            if phash != digest(packet['payload']) or record.get('packet_hash', phash) != phash:
                raise ValueError(f'Packet fingerprint differs: {sid}')
            key = record.get('binding_hash')
            if bound and record.get('kind') != 'original' and (key not in bound or bound[key]['packet'] != packet):
                raise ValueError(f'Pair belongs to another packet: {sid}')
            seen.add(sid)
            rows.append(dict(source=sid, batch=batch, packet_hash=phash, preflight=record))
        if len(seen) != expected:
            raise ValueError(f'Combined preflight count differs at {batch}')
    args.output.mkdir(parents=True, exist_ok=False)
    write_jsonl(args.output / 'sources.jsonl', rows)
    summary = dict(attempts=len(samples), distinct_sources=len(rows), threshold=70,
                   input_sha256={str(p): sha(p) for p in inputs}, formal_training_records=0)
    (args.output / 'summary.json').write_text(json.dumps(summary, indent=2)+'\n', encoding='utf8')
    print(f'Indexed {len(rows)}/{len(samples)} distinct sources')


if __name__ == '__main__':
    main()
