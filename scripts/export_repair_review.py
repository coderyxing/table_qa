"""把 CPU 修复候选导出为可独立复审的材料和两份空白记录。"""

import argparse
import hashlib
import json
from pathlib import Path

from scripts.inspect_review_repairs import inspect_packet
from tableqa.data import digest, read_jsonl, write_jsonl
from tableqa.domain_supervision import CHECKS
from tableqa.row_domain_codec import decode as decode_rows


PRIORITY = (13, 30, 56)
VARIANTS = ('comparison_evidence_candidate', 'retained_rows_candidate')
LABELS = ('跨实体比较证据', '保留删空前证据')


def code(value):
    return ['```json', json.dumps(value, ensure_ascii=False, indent=2), '```', '']


def table(columns, headers, rows):
    def cell(value):
        text = str(value) if value is not None else 'null'
        return text.replace('\\', '\\\\').replace('|', '\\|').replace('\r', ' ').replace('\n', ' ↵ ')

    labels = ['原行 ID', *(f'{column} · {headers.get(column, column)}' for column in columns)]
    return ['| ' + ' | '.join(map(cell, labels)) + ' |',
            '| ' + ' | '.join(['---'] * len(labels)) + ' |',
            *('| ' + ' | '.join(map(cell, [rid, *(row[c] for c in columns)])) + ' |'
              for rid, row in rows), '']


def append_plan(lines, joint, row_count):
    for number, (operation, domain) in enumerate(zip(joint['operations'], joint['step_domains'], strict=True), 1):
        before = ', '.join(decode_rows(domain['input_rows'], row_count)) or '空集'
        after = ', '.join(decode_rows(domain['output_rows'], row_count)) or '空集'
        lines.extend([f'{number}. `{operation["op"]}`', f'   - 输入行域 `{before}`',
                      f'   - 输出行域 `{after}`', ''])
        lines.extend(code({'operation': operation, 'witness': domain['witness']}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--packets', type=Path, required=True)
    parser.add_argument('--cases', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error('Output already exists')
    packets = list(read_jsonl(args.packets))
    cases = list(read_jsonl(args.cases))
    lines = ['# 第三章证据修复候选复审', '',
             '请分别核对每条候选的条件、操作语义、行域和来源、证据充分性及对官方参考答案的支持。',
             '候选尚无新生成的答案。请判断候选交给回答环节的证据是否足以支撑给定参考。',
             '两位审核者各用一份空白表。按候选编号填写通过、不通过或不确定，并注明依据。',
             '本轮复审只覆盖证据修复候选。正式训练还需复核负例、来源隔离和共同预算。', '']
    groups = []
    reviews = []
    for number, (packet, case) in enumerate(zip(packets, cases, strict=True), 1):
        if inspect_packet(packet) != case:
            raise ValueError(f'Q{number} case differs from current deterministic replay')
        if any(key in case for key in VARIANTS):
            groups.append((number, packet, case))
    groups.sort(key=lambda group: (group[0] not in PRIORITY, group[0]))
    for number, packet, case in groups:
        payload = packet['payload']
        sample = payload['sample']
        row_count = len(sample['table']['rows'])
        headers = {f'c{i}': value for i, value in enumerate(sample['table']['headers'])}
        raw_rows = [(f'r{i}', dict(zip(headers, row, strict=True)))
                    for i, row in enumerate(sample['table']['rows'])]
        lines.extend([f'## Q{number}', '', sample['question'], '',
                      f'官方参考答案 `{json.dumps(sample["reference"], ensure_ascii=False)}`', '',
                      '### 完整原表', ''])
        lines.extend(table(headers, headers, raw_rows))
        lines.extend(['### 原操作链', ''])
        append_plan(lines, payload['positive'], row_count)
        for index, (key, label) in enumerate(zip(VARIANTS, LABELS, strict=True), 1):
            if key not in case:
                continue
            candidate = case[key]
            candidate_id = f'Q{number}-{index}'
            candidate_hash = digest({'packet_hash': packet['packet_hash'], 'variant': key, 'candidate': candidate})
            reviews.append({'candidate_id': candidate_id, 'candidate_hash': candidate_hash,
                            'packet_hash': packet['packet_hash'], 'reviewer_id': None,
                            'reviewer_type': None, 'checks': dict.fromkeys(CHECKS), 'notes': ''})
            lines.extend([f'### {candidate_id} · {label}', '', f'候选指纹 `{candidate_hash}`', ''])
            append_plan(lines, candidate['joint'], row_count)
            evidence = candidate['evidence']
            lines.extend(['#### 交给回答环节的证据', ''])
            lines.extend(table(evidence['columns'], evidence['original_headers'],
                               zip(evidence['row_ids'], evidence['rows'], strict=True)))
            lines.extend(['#### 待核对的比较条件与步骤', ''])
            lines.extend(code({key: value for key, value in candidate.items() if key in
                               {'branch_evidence', 'operations_for_review', 'predicates_for_review'}}))
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / 'review-guide.md').write_text('\n'.join(lines), encoding='utf-8')
    for reviewer in ('A', 'B'):
        write_jsonl(args.output / f'reviewer-{reviewer}.jsonl', reviews)
    summary = {'source_sha256': {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                 for p in (args.packets, args.cases)},
               'source_packets_replayed': len(cases), 'questions': len(groups),
               'review_candidates': len(reviews), 'priority': list(PRIORITY)}
    (args.output / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(summary))


if __name__ == '__main__':
    main()
