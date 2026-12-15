"""重放已冻结的第三章题包，导出供复审的证据修复候选。

运行方式：python -m scripts.inspect_review_repairs --review-dir PATH --output PATH
候选只使用原表、操作和执行状态，不读取参考答案或人工标签。
"""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

from tableqa.core import ExecutionError, TableState, run_plan
from tableqa.data import digest, read_jsonl, write_jsonl
from tableqa.domain_supervision import envelope, pack_units, verify_envelope


EXTREME_CUE = re.compile(
    r'\b(highest|lowest|most|fewest|maximum|minimum|earliest|latest|best|worst)\b'
    r'|\bthan (?:any|all) other\b', re.I,
)
COMPARISON_CUE = re.compile(r'\b(same|more|fewer|less|before|after|earlier|later|than|versus)\b', re.I)


def inspect_packet(packet):
    """以稳定列 ID 导出重放值，避免审核材料的列位置与表头错配。"""
    payload = packet['payload']
    if digest(payload) != packet['packet_hash']:
        raise ValueError('Review packet hash differs')
    sample = {key: payload['sample'][key] for key in ('id', 'question', 'table', 'split')}
    if sample['split'] != 'train':
        raise ValueError('Review repair accepts train samples only')
    operations = verify_envelope(sample, payload['positive'])
    initial = TableState.from_table(sample['table'])
    final, trace = run_plan(initial, operations, dependency=False)
    result = {'packet_hash': packet['packet_hash'], 'sample_id': sample['id'],
              'human_approved': False, 'scope_alerts': [], 'mutations': []}
    if not final.rows and COMPARISON_CUE.search(sample['question']):
        cross_entity = comparison_evidence(sample, initial, operations, trace)
        if cross_entity is not None:
            result['comparison_evidence_candidate'] = cross_entity

    # 对空终态，仅在后续操作都是过滤时尝试保留第一个删空步骤的输入。
    # 比较条件完整保存在待复核列表，实际筛选结果仍在原题包。
    for index, step in enumerate(trace[:-1]):
        operation = step['operation']
        if (not final.rows and operation['op'] == 'filter' and step['before']['rows']
                and not step['after']['rows']
                and all(op['op'] == 'filter' for op in operations[index:-1])):
            candidate_ops = [*operations[:index], operations[-1]]
            joint = envelope(sample, candidate_ops)
            candidate, _ = run_plan(initial, candidate_ops, dependency=False)
            result['retained_rows_candidate'] = {
                'first_deferred_step': index, 'predicates_for_review': operations[index:-1],
                'joint': joint, 'evidence': candidate.view(sample['table']['headers']),
                'requires_semantic_review': True,
            }
            break

    # 行数减少本身并不能区分正确的局部极值与过早筛掉比较对象。
    if EXTREME_CUE.search(sample['question']):
        last_filter = None
        for index, step in enumerate(trace):
            op = step['operation']
            if op['op'] == 'filter' and len(step['after']['rows']) < len(step['before']['rows']):
                last_filter = index
            if op['op'] in {'sort', 'select'} and last_filter is not None:
                result['scope_alerts'].append({'step': index, 'prior_filter_step': last_filter,
                                               'input_units': len(step['before']['rows'])})

    def visible(state):
        return state.columns, state.rows, pack_units(state, len(initial.rows))

    for negative in payload['negative_candidates']:
        entry = {'candidate_hash': negative['candidate_hash'], 'kind': negative['kind']}
        try:
            changed, _ = run_plan(initial, negative['operations'], dependency=False)
        except ExecutionError as exc:
            entry.update(outcome='execution_failed', step=exc.operation_index, error=str(exc))
        else:
            # 忽略累计读取日志，仅比较答案环节可见值与有序物理行域。
            entry.update(outcome=('same_visible_output' if visible(final) == visible(changed)
                                  else 'changed_visible_output'), rows=len(changed.rows))
        result['mutations'].append(entry)
    return result


def comparison_evidence(sample, initial, operations, trace):
    """同列两个文本实体须分别命中，再显式保留各自的原行供比较。"""
    question = sample['question'].casefold()
    for index, (left, right) in enumerate(zip(operations[:-2], operations[1:-1])):
        pair = (left, right)
        if not all(op['op'] == 'filter' and op.get('type', 'text') == 'text'
                   and op['cmp'] in {'eq', 'contains'} and isinstance(op.get('value'), str)
                   and op['value'].strip() and op['value'].casefold() in question for op in pair):
            continue
        column = left['column']
        if column != right['column'] or left['value'].casefold() == right['value'].casefold():
            continue
        if not trace[index]['after']['rows'] or trace[index + 1]['after']['rows']:
            continue
        prefix = operations[:index]
        base, _ = run_plan(initial, prefix, dependency=False)
        # 仅处理原始单元，避免把聚合组 ID 当成可展示的源行。
        if 'source_rows' not in pack_units(base, len(initial.rows)):
            continue
        branches = [run_plan(base, [op], dependency=False)[0] for op in pair]
        left_ids, right_ids = (set(branch.row_ids) for branch in branches)
        if not left_ids or not right_ids or left_ids & right_ids:
            continue
        selected = left_ids | right_ids
        literals = list(dict.fromkeys(row[column] for rid, row in zip(base.row_ids, base.rows)
                                      if rid in selected))
        membership = {'op': 'filter', 'column': column, 'cmp': 'in', 'value': literals, 'type': 'text'}
        candidate_ops = [*prefix, membership, operations[-1]]
        candidate, _ = run_plan(initial, candidate_ops, dependency=False)
        if set(candidate.row_ids) != selected:
            continue
        return {
            'branch_evidence': [{'predicate': op, 'row_ids': state.row_ids}
                                for op, state in zip(pair, branches)],
            'operations_for_review': operations[index + 2:-1],
            'joint': envelope(sample, candidate_ops),
            'evidence': candidate.view(sample['table']['headers']),
            'requires_semantic_review': True,
        }
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--review-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error('Output already exists')
    packet_file = args.review_dir / 'packets.jsonl'
    source_hash = hashlib.sha256(packet_file.read_bytes()).hexdigest()
    packets = list(read_jsonl(packet_file))
    cases = [inspect_packet(packet) for packet in packets]
    if hashlib.sha256(packet_file.read_bytes()).hexdigest() != source_hash:
        raise ValueError('Source changed during replay')
    summary = {
        'input_sha256': source_hash, 'packets_replayed': len(cases),
        'retained_rows_cases': sum('retained_rows_candidate' in case for case in cases),
        'comparison_evidence_cases': sum('comparison_evidence_candidate' in case for case in cases),
        'scope_alert_cases': sum(bool(case['scope_alerts']) for case in cases),
        'mutation_outcomes': Counter(m['outcome'] for case in cases for m in case['mutations']),
        'new_human_approvals': 0,
    }
    args.output.mkdir(parents=True, exist_ok=False)
    write_jsonl(args.output / 'cases.jsonl', cases)
    report = json.dumps(summary, indent=2, ensure_ascii=False) + '\n'
    (args.output / 'summary.json').write_text(report, encoding='utf-8')
    print(report, end='')


if __name__ == '__main__':
    main()
