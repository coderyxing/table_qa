"""为已复审的 R4 或 R5 修复题导出可执行的错误对照。"""

import argparse
import json
from pathlib import Path

from scripts.export_repair_negative_review import show_evidence
from scripts.export_repair_review import append_plan
from tableqa.core import TableState, run_plan
from tableqa.data import digest, read_jsonl, write_jsonl
from tableqa.domain_supervision import CHECKS, envelope, verify_envelope


# 保留候选前缀的步数和最终交付列。避免先做已能直接回答问题的计算，
# 再仅从终态删列，因为计算结果可能仍可从逐步见证恢复。
MUTATIONS = {
    8: (0, ('c2', 'c3')), 22: (0, ('c0', 'c2')), 25: (1, ('c3',)),
    29: (0, ('c0', 'c2')), 31: (1, ('c2',)), 43: (2, ('c0',)),
    44: (1, ('c1', 'c2')), 55: (0, ('c2',)), 75: (2, ('c0', 'c2')), 80: (0, ('c1',)),
}
FOLLOWUP_MUTATIONS = {
    36: (0, ('c1', 'c2')), 37: (1, ('c0',)), 39: (0, ('c0', 'c2')),
    46: (0, ('c1',)), 49: (1, ('c2',)), 64: (1, ('c0', 'c2', 'c6')),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--followup', action='store_true', help='导出 R5 批次')
    args = parser.parse_args()
    root = args.root
    batch = 'R5' if args.followup else 'R4'
    mutation_specs = FOLLOWUP_MUTATIONS if args.followup else MUTATIONS
    folder = 'prefix100-r5-tabfact-repairs-20261208' if args.followup else 'prefix100-next-tabfact-repairs-20261208'
    review = root / folder
    packets = list(read_jsonl(root / 'prefix100-human-review/packets.jsonl'))
    candidates, a, b = (read_jsonl(review / name) for name in
                        ('candidates.jsonl', 'reviewer-A.jsonl', 'reviewer-B.jsonl'))
    lines = [f'# {batch} 错误对照复审', '', '每条填「错误／合法／不确定」和一句理由。',
             '请结合实际交付和执行见证核对，引用原表时不要向候选补回未交付的值。', '']
    outputs, templates = [], []
    for candidate, left, right in zip(candidates, a, b, strict=True):
        cid = candidate['candidate_id']
        fingerprint = candidate['candidate_hash']
        if (digest({k: v for k, v in candidate.items() if k != 'candidate_hash'}) != fingerprint
                or any(r['candidate_id'] != cid or r['candidate_hash'] != fingerprint
                       or r['reviewer_id'] != f'reviewer_{who}' or r['reviewer_type'] != 'human'
                       or set(r['checks']) != set(CHECKS)
                       for r, who in zip((left, right), 'AB', strict=True))):
            raise ValueError(f'Positive review binding differs: {cid}')
        q = int(cid[1:].split('-')[0])
        passed = all(x is True for r in (left, right) for x in r['checks'].values())
        if args.followup and not passed:
            if q in mutation_specs:
                raise ValueError(f'Expected both reviewers to approve: {cid}')
            continue
        if not passed or q not in mutation_specs:
            raise ValueError(f'Unexpected positive review status: {cid}')
        packet = packets[q - 1]
        payload = packet['payload']
        phash = candidate['packet_hash']
        if packet['packet_hash'] != phash or digest(payload) != phash or payload['sample']['split'] != 'train':
            raise ValueError(f'Source packet differs: {cid}')
        sample = payload['sample']
        positive = verify_envelope(sample, candidate['joint'])
        initial = TableState.from_table(sample['table'])
        headers = sample['table']['headers']
        state, _ = run_plan(initial, positive)
        if state.view(headers) != candidate['evidence']:
            raise ValueError(f'Positive evidence differs: {cid}')
        keep, columns = mutation_specs[q]
        ops = [*positive[:keep], {'op': 'project', 'columns': list(columns)}, positive[-1]]
        joint = envelope(sample, ops)
        altered, _ = run_plan(initial, ops)
        evidence = altered.view(headers)
        if not altered.rows or evidence == candidate['evidence']:
            raise ValueError(f'Expected changed nonempty evidence: {cid}')
        nid = f'{cid}/N1'
        value = dict(candidate_hash=fingerprint, packet_hash=phash, negative_id=nid,
                     joint=joint, evidence=evidence)
        negative_hash = digest(value)
        outputs.append(dict(value, negative_hash=negative_hash))
        templates.append(dict(negative_id=nid, negative_hash=negative_hash, reviewer_id=None,
                              reviewer_type=None, negative_invalid=None, notes=''))
        lines.extend([f'## {nid}', '', sample['question'], '', f'官方参考 `{sample["reference"]}`。', '',
                      '### 修复链交付证据', ''])
        show_evidence(lines, candidate['evidence'])
        lines.extend(['### 对照链实际执行及见证', ''])
        append_plan(lines, joint, len(initial.rows))
        lines.extend(['### 对照链交付证据', ''])
        show_evidence(lines, evidence)
    if len(outputs) != len(mutation_specs):
        raise ValueError('Incomplete candidate coverage')
    out = args.output
    out.mkdir(parents=True, exist_ok=False)
    write_jsonl(out / 'negative-candidates.jsonl', outputs)
    for who in 'AB':
        write_jsonl(out / f'reviewer-{who}.jsonl', templates)
    (out / 'review-guide.md').write_text('\n'.join(lines), encoding='utf8')
    (out / 'reply-template.txt').write_text('审核者 A 或 B\n' + '\n'.join(f'{r["negative_id"]}：' for r in templates) + '\n', encoding='utf8')
    summary = {'replayed': len(outputs), 'reviewed': 0, 'candidate_ids': [r['negative_id'] for r in outputs]}
    (out / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf8')
    print(json.dumps(summary))


if __name__ == '__main__':
    main()
