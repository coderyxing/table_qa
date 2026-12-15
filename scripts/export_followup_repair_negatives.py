"""为首轮未获共同判错的修复题导出第二轮对照。"""

import argparse
import json
from pathlib import Path

from scripts.export_repair_negative_review import show_evidence
from scripts.export_repair_review import VARIANTS, code
from tableqa.core import TableState, run_plan
from tableqa.data import digest, read_jsonl, write_jsonl
from tableqa.domain_supervision import envelope, verify_envelope


# 人工选定待审改动，去掉可能恢复目标值的替代字段。
# Q42 单独缩小分组前的行域，保留已有积分筛选但丢掉一个候选组合。
DROP_COLUMNS = {
    'Q14-2': {'c4', 'c5'}, 'Q18-2': {'c1', 'c3'}, 'Q40-2': {'c0', 'c2'},
    'Q45-2': {'c2', 'c3'}, 'Q51-2': {'c2', 'c4'}, 'Q54-2': {'c4', 'c6'},
    'Q73-2': {'c1', 'c2', 'c4', 'c5'},
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    root = args.root
    first = root / 'prefix100-repair-negative-review-20261208'
    prior = {key: list(read_jsonl(first / filename)) for key, filename in
             [('options', 'negative-candidates.jsonl'), ('A', 'reviewer-A.jsonl'), ('B', 'reviewer-B.jsonl')]}
    eligible, shared = set(), set()
    for option, a, b in zip(prior['options'], prior['A'], prior['B'], strict=True):
        nid = option['negative_id']
        if any(r['negative_id'] != nid or r['negative_hash'] != option['negative_hash']
               or r['reviewer_id'] != f'reviewer_{who}' or r['reviewer_type'] != 'human'
               for r, who in zip((a, b), 'AB', strict=True)):
            raise ValueError(f'First-round review binding differs: {nid}')
        cid = nid.split('/')[0]
        eligible.add(cid)
        if a['negative_invalid'] is b['negative_invalid'] is True:
            shared.add(cid)
    if eligible - shared != (set(DROP_COLUMNS) | {'Q42-2'}):
        raise ValueError('First-round unresolved sources changed')
    packets = list(read_jsonl(root / 'prefix100-human-review/packets.jsonl'))
    cases = list(read_jsonl(root / 'prefix100-review-repairs-v3-20261208/cases.jsonl'))
    lines = ['# 第二轮错误对照复审', '',
             '每条填「错误／合法／不确定」并说明依据。第 3 条对照沿用 N3 编号。', '']
    outputs, templates = [], []
    for cid in sorted(eligible - shared):
        q, variant_no = map(int, cid[1:].split('-'))
        packet, case = packets[q - 1], cases[q - 1]
        phash = packet['packet_hash']
        if case['packet_hash'] != phash or digest(packet['payload']) != phash:
            raise ValueError(f'Packet differs: {cid}')
        sample = packet['payload']['sample']
        variant = VARIANTS[variant_no - 1]
        repair = case[variant]
        chash = digest(dict(packet_hash=phash, variant=variant, candidate=repair))
        previous = [n for n in prior['options'] if n['negative_id'].split('/')[0] == cid]
        if {n['candidate_hash'] for n in previous} != {chash} or sample['split'] != 'train':
            raise ValueError(f'Candidate differs: {cid}')
        positive = verify_envelope(sample, repair['joint'])
        if cid == 'Q42-2':
            if [op['op'] for op in positive] != ['filter', 'group_aggregate', 'abstract']:
                raise ValueError('Unexpected Q42 evidence chain')
            ops = [positive[0], {'op': 'select', 'mode': 'first', 'n': 1}, *positive[1:]]
            change = '积分筛选后只保留第一条记录，再按组合分组计数'
        else:
            drop = DROP_COLUMNS[cid]
            columns = repair['evidence']['columns']
            keep = [col for col in columns if col not in drop]
            if not drop <= set(columns) or not keep:
                raise ValueError(f'Unexpected projection columns: {cid}')
            ops = [*positive[:-1], {'op': 'project', 'columns': keep}, positive[-1]]
            change = '移除交付字段 ' + '、'.join(sorted(drop))
        joint = envelope(sample, ops)
        prepared, _ = run_plan(TableState.from_table(sample['table']), ops)
        evidence = prepared.view(sample['table']['headers'])
        if evidence == repair['evidence'] or any(evidence == n['evidence'] for n in previous):
            raise ValueError(f'Repeated visible evidence: {cid}')
        nid = cid + '/N3'
        payload = dict(candidate_hash=chash, packet_hash=phash, negative_id=nid, change=change,
                       joint=joint, evidence=evidence)
        negative_hash = digest(payload)
        outputs.append(dict(payload, negative_hash=negative_hash))
        templates.append(dict(negative_id=nid, negative_hash=negative_hash, reviewer_id=None,
                              reviewer_type=None, negative_invalid=None, notes=''))
        lines.extend([f'## {nid}', '', sample['question'], '', f'官方参考 `{sample["reference"]}`。', '',
                      '### 修复链交付证据', ''])
        show_evidence(lines, repair['evidence'])
        lines.extend([f'### 新对照：{change}', ''])
        show_evidence(lines, evidence)
        lines.extend(code(joint))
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
