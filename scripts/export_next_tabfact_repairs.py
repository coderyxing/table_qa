"""重放余下 TabFact 训练题的范围和证据修复，导出双人复审包。"""

import argparse
import json
from pathlib import Path

from scripts.export_repair_negative_review import show_evidence
from scripts.export_repair_review import append_plan, table
from tableqa.core import TableState, run_plan
from tableqa.data import digest, read_jsonl, write_jsonl
from tableqa.domain_supervision import CHECKS, envelope, verify_envelope


# 下标为原链中要保留的步骤。候选只改变交付的证据，参考答案不参与修改。
PLANS = {
    8: ((1,), '保留全赛季的观众排序与日期，供核对全局最高和日期。'),
    22: ((0, 1), '交付每个轮次的完整计数，将第 2 轮的计数与 3 比较。'),
    25: ((0, 1), '交付阿根廷的测试赛及其日期、场次名称，供核对首场。'),
    29: ((2,), '按车队交付全部获胜计数，将目标车队是否恰为 6 胜交给回答环节。'),
    31: ((0,), '交付全部目标底盘记录，供核对积分与年份。'),
    43: ((0, 1), '排序前剔除 Total，交付其余实际生态区的完整占比。'),
    44: ((0,), '定位日期后保留原表的最高得分球员字段。'),
    55: ((0, 1), '交付所有导演的计数，避免先筛目标导演再取最大。'),
    75: ((), '分别重放两场对阵，再验证合并后的行域与两场并集一致。'),
    80: ((), '交付原表全部赛事、搭档和场地信息，以便检查三个条件。'),
}

FOLLOWUP = {
    23: ((0,), None, '保留全部剧集与观众量，供在有数值的记录中分别核对最高和最低。'),
    36: ((0,), None, '保留整季的剧集与观众量。表头 season 在此表列的是季内集序，季数由表标题确定。'),
    37: ((0,), ['c0', 'c4', 'c7'], '同时交付大麦和小麦的西澳产量与全表总产量，供核对题面的地区口径。'),
    39: ((0,), None, '交付全部对阵及两回合总比分，供比较比分差距。'),
    46: ((), ['c1', 'c2'], '保留每支音乐录影带的完整时长记录，供换算秒数并计算平均。'),
    49: ((0,), ['c2', 'c6'], '定位 New York 的比赛后保留场馆原文，供核对含观众人数的场馆字段。'),
    64: ((0,), ['c0', 'c1', 'c2', 'c3', 'c6'], '保留同一天的主客队及双方比分，供核对目标对阵是否打平。'),
}


def repaired_ops(question, original, sample):
    indices, _ = PLANS[question]
    ops = [original[i] for i in indices]
    if question == 43:
        ops.insert(1, {'op': 'filter', 'column': 'c0', 'cmp': 'ne', 'value': 'total', 'type': 'text'})
    if question == 75:
        initial = TableState.from_table(sample['table'])
        left, _ = run_plan(initial, original[:2])
        right, _ = run_plan(initial, original[2:4])
        if len(left.rows) != 1 or len(right.rows) != 1 or left.row_ids == right.row_ids:
            raise ValueError('Cannot independently identify both games')
        for column in ('c0', 'c2'):
            ops.append({'op': 'filter', 'column': column, 'cmp': 'in', 'type': 'text',
                        'value': [left.rows[0][column], right.rows[0][column]]})
        merged, _ = run_plan(initial, ops)
        if set(merged.row_ids) != set(left.row_ids + right.row_ids):
            raise ValueError('Membership filters admitted cross-paired games')
    return [*ops, original[-1]]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--followup', action='store_true', help='导出后续七道题')
    args = parser.parse_args()
    root = args.root
    frozen = root / 'prefix100-repair-pair-bindings-20261208'
    original_gate = json.loads((frozen / 'joint-preflight.json').read_text())
    new_gate = json.loads((root / 'prefix100-repair-negative-followup-v2-20261208/joint-preflight.json').read_text())
    excluded = {v['source'] for v in original_gate['sources']}
    excluded.update(v['source'] for v in new_gate['cases'] if v['fits'])
    if args.followup:
        for folder in ('prefix100-next-tabfact-negatives-20261208', 'prefix100-original-negative-followup-20261208'):
            stage = json.loads((root / folder / 'joint-preflight.json').read_text())
            excluded.update(v['source'] for v in stage['cases'] if v['fits'])
        if len(excluded) != stage['total']:
            raise ValueError('Previous preflight coverage differs')
    isolation = {v['id']: v for v in json.loads((frozen / 'official-tabfact-isolation.json').read_text())['cases']}
    packets = list(read_jsonl(root / 'prefix100-human-review/packets.jsonl'))
    records, templates = [], []
    lines = ['# 第三章下一批证据修复候选', '',
             '两位审核者分别核对条件完整性、操作语义、行域与来源见证、证据充分性和参考支持。',
             '标签为通过、不通过或不确定。请按候选实际交付的证据判断。', '']
    plans = FOLLOWUP if args.followup else {q: (keep, None, why) for q, (keep, why) in PLANS.items()}
    for number, (indices, projection, explanation) in plans.items():
        packet = packets[number - 1]
        payload = packet['payload']
        sample = payload['sample']
        if (packet['packet_hash'] != digest(payload) or sample['id'] in excluded
                or sample['split'] != 'train' or not isolation[sample['id']]['passes']):
            raise ValueError(f'Invalid or already screened source: Q{number}')
        original = verify_envelope(sample, payload['positive'])
        if args.followup:
            ops = [original[i] for i in indices]
            if projection:
                ops.append({'op': 'project', 'columns': projection})
            ops.append(original[-1])
        else:
            ops = repaired_ops(number, original, sample)
        state = TableState.from_table(sample['table'])
        before, _ = run_plan(state, original)
        after, _ = run_plan(state, ops)
        headers = sample['table']['headers']
        if not after.rows or before.view(headers) == after.view(headers):
            raise ValueError(f'Candidate did not recover different evidence: Q{number}')
        cid = f'Q{number}-R{5 if args.followup else 4}'
        candidate = {'candidate_id': cid, 'packet_hash': packet['packet_hash'], 'joint': envelope(sample, ops),
                     'evidence': after.view(headers), 'explanation': explanation}
        fingerprint = digest(candidate)
        records.append(dict(candidate, candidate_hash=fingerprint))
        templates.append(dict(candidate_id=cid, candidate_hash=fingerprint, reviewer_id=None,
                              reviewer_type=None, checks=dict.fromkeys(CHECKS), notes=''))
        lines.extend([f'## {cid}', '', sample['question'], '', f'表标题：{sample.get("title", "")}', '',
                      f'官方参考 `{sample["reference"]}`。', '',
                      explanation, '', '### 完整原表', ''])
        names = {f'c{i}': name for i, name in enumerate(headers)}
        lines.extend(table(names, names, [(f'r{i}', dict(zip(names, cells, strict=True)))
                                          for i, cells in enumerate(sample['table']['rows'])]))
        lines.extend(['### 原操作链', ''])
        append_plan(lines, payload['positive'], len(state.rows))
        lines.extend(['### 修复链逐步见证', ''])
        append_plan(lines, candidate['joint'], len(state.rows))
        lines.extend(['### 修复链交付证据', ''])
        show_evidence(lines, candidate['evidence'])
    args.output.mkdir(parents=True, exist_ok=False)
    write_jsonl(args.output / 'candidates.jsonl', records)
    for who in 'AB':
        write_jsonl(args.output / f'reviewer-{who}.jsonl', templates)
    (args.output / 'review-guide.md').write_text('\n'.join(lines), encoding='utf8')
    (args.output / 'reply-template.txt').write_text('审核者 A 或 B\n' + '\n'.join(f'{r["candidate_id"]}：' for r in records)+'\n', encoding='utf8')
    summary = dict(replayed=len(records), prior_preflight=len(excluded), reviewed=0,
                   candidates=[r['candidate_id'] for r in records])
    (args.output / 'summary.json').write_text(json.dumps(summary, indent=2)+'\n', encoding='utf8')
    print(json.dumps(summary))


if __name__ == '__main__':
    main()
