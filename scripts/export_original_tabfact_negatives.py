"""为原链已获双人通过、但缺错误对照的 TabFact 题导出新对照。"""

import argparse
import json
from pathlib import Path

from scripts.export_repair_negative_review import show_evidence
from scripts.export_repair_review import append_plan
from tableqa.core import TableState, run_plan
from tableqa.data import digest, read_jsonl, write_jsonl
from tableqa.domain_supervision import CHECKS, envelope, verify_envelope


# 保留原链前缀的步数和交付列。把可能直接暴露答案的条件留在前缀之外。
PROJECTIONS = {
    1: (0, ['c0']), 2: (0, ['c0', 'c3']), 3: (2, ['c0']),
    4: (1, ['c3', 'c4']), 7: (1, ['c1', 'c2']), 9: (1, ['c0']), 10: (1, ['c0']),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    root = args.root
    review = root / 'prefix100-human-review'
    names = ('packets.jsonl', 'reviewer-A.jsonl', 'reviewer-B-human.jsonl')
    packets, a, b = (read_jsonl(review / name) for name in names)
    preflight = (
        'prefix100-repair-pair-bindings-20261208',
        'prefix100-repair-negative-followup-v2-20261208',
        'prefix100-next-tabfact-negatives-20261208',
    )
    prior, n3, r4 = (json.loads((root / d / 'joint-preflight.json').read_text()) for d in preflight)
    seen = {v['source'] for v in prior['sources']}
    seen.update(v['source'] for run in (n3, r4) for v in run['cases'] if v['fits'])
    if len(seen) != r4['total']:
        raise ValueError('Previous preflight source coverage differs')
    isolation = json.loads((root / preflight[0] / 'official-tabfact-isolation.json').read_text())
    clear = {v['id'] for v in isolation['cases'] if v['passes']}
    outputs, templates = [], []
    lines = ['# 已通过原链的新对照复审', '', '每条填「错误／合法／不确定」及一句理由。',
             '按对照实际交付及执行见证判断，原链五项无需重填。', '']
    for q, (keep, columns) in PROJECTIONS.items():
        packet = packets[q - 1]
        payload = packet['payload']
        phash = packet['packet_hash']
        sample = payload['sample']
        left, right = a[q - 1], b[q - 1]
        if (digest(payload) != phash or sample['split'] != 'train' or sample['id'] not in clear
                or sample['id'] in seen or any(r['packet_hash'] != phash
                or r['reviewer_id'] != f'reviewer_{who}' or r['reviewer_type'] != 'human'
                or set(r['checks']) != set(CHECKS) or any(x is not True for x in r['checks'].values())
                for r, who in zip((left, right), 'AB', strict=True))):
            raise ValueError(f'Source or original review differs: Q{q}')
        if any(left['negative_invalid'][k] is right['negative_invalid'][k] is True for k in left['negative_invalid']):
            raise ValueError(f'Original chain already has jointly rejected negative: Q{q}')
        positive = verify_envelope(sample, payload['positive'])
        ops = [*positive[:keep], {'op': 'project', 'columns': columns}, positive[-1]]
        joint = envelope(sample, ops)
        initial = TableState.from_table(sample['table'])
        original, _ = run_plan(initial, positive)
        altered, _ = run_plan(initial, ops)
        headers = sample['table']['headers']
        before, after = original.view(headers), altered.view(headers)
        if not after['rows'] or before == after:
            raise ValueError(f'Expected changed nonempty evidence: Q{q}')
        nid = f'Q{q}-原链/N3'
        body = dict(negative_id=nid, packet_hash=phash, joint=joint, evidence=after)
        nhash = digest(body)
        outputs.append(dict(body, negative_hash=nhash))
        templates.append(dict(negative_id=nid, negative_hash=nhash, reviewer_id=None,
                              reviewer_type=None, negative_invalid=None, notes=''))
        lines.extend([f'## {nid}', '', sample['question'], '', f'官方参考 `{sample["reference"]}`。', '',
                      '### 原链交付证据', ''])
        show_evidence(lines, before)
        lines.extend(['### 新对照实际操作和逐步见证', ''])
        append_plan(lines, joint, len(initial.rows))
        lines.extend(['### 新对照交付证据', ''])
        show_evidence(lines, after)
    out = args.output
    out.mkdir(parents=True, exist_ok=False)
    write_jsonl(out / 'negative-candidates.jsonl', outputs)
    for who in 'AB':
        write_jsonl(out / f'reviewer-{who}.jsonl', templates)
    (out / 'review-guide.md').write_text('\n'.join(lines), encoding='utf8')
    (out / 'reply-template.txt').write_text('审核者 A 或 B\n' + '\n'.join(f'{r["negative_id"]}：' for r in templates) + '\n', encoding='utf8')
    summary = dict(replayed=len(outputs), previous=len(seen), reviewed=0, candidates=[r['negative_id'] for r in outputs])
    (out / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == '__main__':
    main()
