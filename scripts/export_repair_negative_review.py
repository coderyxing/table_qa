"""为双审通过的修复链导出可执行的待审负例。"""

import argparse
import hashlib
import json
from pathlib import Path

from scripts.export_repair_review import VARIANTS, code, table
from tableqa.core import ExecutionError, TableState, run_plan
from tableqa.data import digest, read_jsonl, write_jsonl
from tableqa.domain_supervision import CHECKS, envelope, verify_envelope


def proposals(candidate, positive, original):
    """先尝试丢掉比较对象或字段，再重放原链作为对照。"""
    terminal = positive[-1]
    for branch in candidate.get('branch_evidence', []):
        for i, op in enumerate(positive[:-1]):
            if op['op'] == 'filter' and op['cmp'] == 'in' and op['column'] == branch['predicate']['column']:
                yield '仅保留一个比较对象', [*positive[:i], branch['predicate'], *positive[i + 1:]]
                break
    for op in candidate.get('predicates_for_review', []):
        column = op['column']
        columns = [c for c in candidate['evidence']['columns'] if c != column]
        if len(columns) < len(candidate['evidence']['columns']) and columns:
            yield f'移除交付字段 {column}', [*positive[:-1], {'op': 'project', 'columns': columns}, terminal]
    yield '恢复原操作链', original


def replay_options(sample, candidate, original_joint):
    positive = verify_envelope(sample, candidate['joint'])
    original = verify_envelope(sample, original_joint)
    initial = TableState.from_table(sample['table'])
    headers = sample['table']['headers']
    main, _ = run_plan(initial, positive)
    if main.view(headers) != candidate['evidence']:
        raise ValueError('Repaired candidate evidence differs from replay')
    selected = []
    seen = set()
    for change, ops in proposals(candidate, positive, original):
        try:
            prepared, _ = run_plan(initial, ops)
            joint = envelope(sample, ops)
        except (ExecutionError, ValueError):
            continue
        evidence = prepared.view(headers)
        visible = digest(evidence)
        if evidence == candidate['evidence'] or visible in seen:
            continue
        selected.append(dict(change=change, joint=joint, evidence=evidence))
        seen.add(visible)
        if len(selected) == 2:
            break
    return selected


def show_evidence(lines, value):
    if not value['rows']:
        lines.extend(['交付行为空。', ''])
    else:
        lines.extend(table(value['columns'], value['original_headers'],
                           zip(value['row_ids'], value['rows'], strict=True)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error('Output already exists')
    root = args.root
    review = root / 'prefix100-repair-human-review-20261208'
    paths = [review / 'reviewer-A.jsonl', review / 'reviewer-B.jsonl',
             root / 'prefix100-human-review/packets.jsonl',
             root / 'prefix100-review-repairs-v3-20261208/cases.jsonl']
    source_hashes = [hashlib.sha256(p.read_bytes()).hexdigest() for p in paths]
    a, b, packets, cases = map(read_jsonl, paths)
    lines = ['# 修复链错误对照复审', '',
             '对每条 N 候选填「错误／合法／不确定」，并写一句依据。原正链的五项判断无需重填。',
             '判断这条链的交付证据能否完成原题。少一个操作但仍足以核对题意时，可以判为合法。',
             '所有 N 候选均已通过 CPU 执行并产生不同的交付证据，标签由审核者填写。', '']
    exports, templates, uncovered = [], [], []
    for left, right in zip(a, b, strict=True):
        ident = left['candidate_id']
        if (right['candidate_id'] != ident or left['reviewer_id'] != 'reviewer_A'
                or right['reviewer_id'] != 'reviewer_B'
                or any(r['reviewer_type'] != 'human' or set(r['checks']) != set(CHECKS) for r in (left, right))):
            raise ValueError(f'Review identities or fields differ for {ident}')
        if not all(r['checks'][k] is True for r in (left, right) for k in CHECKS):
            continue
        q, v = map(int, ident[1:].split('-'))
        original, case = packets[q - 1], cases[q - 1]
        sample = original['payload']['sample']
        variant = VARIANTS[v - 1]
        candidate = case[variant]
        packet_hash = original['packet_hash']
        candidate_hash = digest(dict(packet_hash=packet_hash, variant=variant, candidate=candidate))
        if (sample['split'] != 'train' or digest(original['payload']) != packet_hash
                or case['packet_hash'] != packet_hash or any(r['packet_hash'] != packet_hash
                or r['candidate_hash'] != candidate_hash for r in (left, right))):
            raise ValueError(f'Candidate binding differs for {ident}')
        options = replay_options(sample, candidate, original['payload']['positive'])
        if not options:
            uncovered.append(ident)
        lines.extend([f'## {ident}', '', sample['question'], '',
                      f'官方参考 `{sample["reference"]}`（1 为真，0 为假）。', '', '### 修复链交付结果', ''])
        show_evidence(lines, candidate['evidence'])
        for i, option in enumerate(options, 1):
            negative_id = f'{ident}/N{i}'
            payload = dict(candidate_hash=candidate_hash, packet_hash=packet_hash, negative_id=negative_id, **option)
            negative_hash = digest(payload)
            exports.append(dict(payload, negative_hash=negative_hash))
            templates.append(dict(negative_id=negative_id, negative_hash=negative_hash, reviewer_id=None,
                                  reviewer_type=None, negative_invalid=None, notes=''))
            lines.extend([f'### {negative_id} · {option["change"]}', ''])
            show_evidence(lines, option['evidence'])
            lines.extend(['操作和逐步见证', '', *code(option['joint'])])
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in paths] != source_hashes:
        raise ValueError('Input files changed while preparing review')
    args.output.mkdir(parents=True, exist_ok=False)
    write_jsonl(args.output / 'negative-candidates.jsonl', exports)
    for reviewer in ('A', 'B'):
        write_jsonl(args.output / f'reviewer-{reviewer}.jsonl', templates)
    (args.output / 'review-guide.md').write_text('\n'.join(lines), encoding='utf-8')
    reply = '审核者 A 或 B\n' + '\n'.join(f'{row["negative_id"]}：' for row in templates) + '\n'
    (args.output / 'reply-template.txt').write_text(reply, encoding='utf-8')
    summary = dict(source_sha256=dict(zip(map(str, paths), source_hashes, strict=True)),
                   sources_covered=len({o['candidate_hash'] for o in exports}),
                   negative_candidates=len(exports), uncovered=uncovered, approved_negatives=0)
    (args.output / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(summary))


if __name__ == '__main__':
    main()
