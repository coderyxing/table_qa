"""训练侧表头结构规则CPU验收：先冻结，再评估，不读取开发/确认/test。

所有候选都保留为结构建议，不批准训练。结构评估按3977张原表计数，
消息/预算按4096个已存在训练来源计数。target字段只随JSON容器解析，
不参与规则、抽样、上下文、消息或审核题面构造。
"""
import argparse
from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path

from tableqa.column_context import declaration, build_context, verify_context
from tableqa.data import digest, table_fingerprint
from tableqa.header_structure import infer_structure, candidate_messages, validate_config, normalized


SOURCE = Path('runs/accuracy-qa-scale-4096-20261115/final-verified/fetaqa')
CODE = ['tableqa/header_structure.py', 'tableqa/column_context.py', 'scripts/audit_training_header_structure.py']


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def read_rows(path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def inputs(workspace, root):
    samples = read_rows(workspace / SOURCE / 'source-samples.jsonl')
    records = read_rows(workspace / SOURCE / 'records.jsonl')
    partition = load(root / 'source-partition.json')
    require(partition['source_path'] == (SOURCE / 'source-samples.jsonl').as_posix() and
            partition['source_sha256'] == sha(workspace / partition['source_path']), 'Source partition identity changed')
    require(len(samples) == len(records) == 4096, 'Original 4096 train sources required')
    seen = set()
    for sample, record in zip(samples, records):
        require(sample['split'] == record['split'] == 'train' and
                sample['dataset'] == record['dataset'] == 'fetaqa', 'Only FeTaQA train sources allowed')
        require(sample['id'] == record['id'] and sample['id'] not in seen and
                record['source_sample_hash'] == digest(sample), 'Source/record binding changed')
        require(record['stage'] == 'qa' and record['supervision_source'] == 'official_train_answer', 'Wrong historical record kind')
        seen.add(sample['id'])
    tables = {digest(s['table']): s['table'] for s in samples}
    require(set(tables) == set(partition['table_partitions']), 'Table partition coverage changed')
    design = {table_fingerprint(table) for h, table in tables.items() if partition['table_partitions'][h] == 'design'}
    audit = {table_fingerprint(table) for h, table in tables.items() if partition['table_partitions'][h] == 'audit'}
    require(not design & audit, 'Structure audit shares table content with rule design')
    require(all(partition['table_partitions'][h] == 'design' for h in partition['initial_survey_tables']),
            'Previously inspected survey table entered held-out audit')
    return samples, records, tables, partition


def freeze(workspace, root):
    samples, records, tables, partition = inputs(workspace, root)
    config = load(workspace / 'configs/header_structure_candidate_v1.json')
    validate_config(config)
    protocol = {'scope': 'training-side CPU structure candidate; no model training or GPU',
                'source_hashes': {str(SOURCE / name).replace('\\', '/'): sha(workspace / SOURCE / name)
                                  for name in ['source-samples.jsonl', 'records.jsonl', 'training-budget.json']},
                'source_partition_hash': digest(partition), 'config': config,
                'code_hashes': {name: sha(workspace / name) for name in CODE},
                'rule_design_tables': partition['design_count'], 'structure_audit_tables': partition['audit_count'],
                'source_questions': len(samples), 'unique_tables': len(tables),
                'review_selection': {'positive': 24, 'duplicate_parent_abstain': 24, 'other_abstain': 12,
                                     'order': 'digest([header-structure-review-v1, ordered_table_hash])'},
                'benchmark_dev_confirmation_test_read': False, 'training_approved': False}
    protocol['method_hash'] = digest(protocol)
    path = root / 'protocol.json'
    if path.exists():
        require(load(path) == protocol, 'Preserve existing frozen structure protocol')
    else:
        save(path, protocol)
    print(json.dumps({'frozen': True, 'method_hash': protocol['method_hash']}))


def selected_view(messages, sample):
    """固定保留末行的CPU夹具，不根据题目、答案、标注决定行域。"""
    payload = json.loads(messages[1]['content'])
    require(payload['phase'] == 'qa' and payload['question'] == sample['question'] and
            payload['task'] == sample['task'], 'Historical QA prompt mismatch')
    evidence = payload['evidence']
    expected_columns = [f'c{i}' for i in range(len(sample['table']['headers']))] if sample['table']['rows'] else []
    require(evidence['format'] == 'table' and
            [c['column'] for c in evidence['columns']] == expected_columns,
            'Original full-table QA columns required')
    n = len(sample['table']['rows'])
    evidence['rows'] = [{'row_id': f'r{n-1}', 'values': sample['table']['rows'][-1]}] if n else []
    payload['empty_result'] = not n
    result = deepcopy(messages)
    result[1]['content'] = json.dumps(payload, ensure_ascii=False)
    return result


def audit(workspace, root, tokenize=False):
    protocol = load(root / 'protocol.json')
    for name, expected in {**protocol['source_hashes'], **protocol['code_hashes']}.items():
        require(sha(workspace / name) == expected, 'Frozen code/input changed: ' + name)
    samples, records, tables, partition = inputs(workspace, root)
    require(digest(partition) == protocol['source_partition_hash'], 'Partition changed after freeze')
    require(load(workspace / 'configs/header_structure_candidate_v1.json') == protocol['config'], 'Frozen config changed')
    decisions, review_strata = [], {'positive': [], 'duplicate_parent_abstain': [], 'other_abstain': []}
    replayed = 0
    for h, table in sorted(tables.items()):
        # 决策器只收到矩阵，没有ID、题目或监督字段。
        minimal = {'table': table}
        decision = infer_structure(minimal, protocol['config'])
        candidate = decision['status'] == 'candidate'
        if candidate:
            declared = declaration(minimal, decision['context_rows'])
            columns = [f'c{i}' for i in range(len(table['headers']))]
            context = build_context(minimal, declared, columns)
            verify_context(minimal, declared, columns, context)
            replayed += 1
        row = {'table_hash': h, 'partition': partition['table_partitions'][h], 'decision': decision,
               'duplicate_parent': len({normalized(h) for h in table['headers']}) < len(table['headers']), 'training_approved': False}
        decisions.append(row)
        if row['partition'] == 'audit':
            stratum = 'positive' if candidate else 'duplicate_parent_abstain' if row['duplicate_parent'] else 'other_abstain'
            review_strata[stratum].append(row)
    # 抽审只用冻结的结构分层与哈希顺序，不看答案、任务成绩或标注。
    review = []
    for stratum, rows in review_strata.items():
        for row in sorted(rows, key=lambda r: digest(['header-structure-review-v1', r['table_hash']]))[:protocol['review_selection'][stratum]]:
            table = tables[row['table_hash']]
            review.append({'table_hash': row['table_hash'], 'stratum': stratum,
                           'decision': row['decision'], 'headers': table['headers'],
                           'first_rows': table['rows'][:4], 'original_row_count': len(table['rows']),
                           'structural_role_review': None, 'human_reviewed': False})
    tokenizer = None
    if tokenize:
        from scripts.check_column_context_budget import verify_tokenizer
        from transformers import AutoTokenizer
        tokroot = workspace / 'runs/hitab-extension-20261117/qa-tokenizer'
        tokenizer_identity = verify_tokenizer(tokroot)
        tokenizer = AutoTokenizer.from_pretrained(tokroot, local_files_only=True)
    message_rows = []
    for i, (sample, record) in enumerate(zip(samples, records)):
        old = record['messages']
        full, decision = candidate_messages(old, sample, protocol['config'])
        partial = selected_view(old, sample)
        selected, _ = candidate_messages(partial, sample, protocol['config'])
        if decision['status'] == 'candidate':
            full_context = json.loads(full[1]['content'])['declared_column_context']
            selected_context = json.loads(selected[1]['content'])['declared_column_context']
            require(full_context == selected_context, 'Full/selected view column context differs')
            original_hash = digest(sample)
            changed = {'table': sample['table'], 'question': sample['question'], 'task': sample['task']}
            require(candidate_messages(old, changed, protocol['config'])[0] == full and digest(sample) == original_hash,
                    'Messages depend on private metadata or mutate source')
        else:
            require(full == old and selected == partial, 'Abstention changed original messages')
        row = {'source_id': sample['id'], 'table_hash': digest(sample['table']), 'status': decision['status'],
               'original_messages_hash': digest(old), 'candidate_messages_hash': digest(full),
               'selected_messages_hash': digest(selected), 'same_column_context': True,
               'training_approved': False}
        if tokenizer is not None:
            for key, messages in [('original', old), ('candidate', full), ('selected', selected)]:
                row[key + '_input_tokens'] = len(tokenizer.apply_chat_template(messages, tokenize=True, add_generation_prompt=True))
            row['candidate_over_3584'] = row['candidate_input_tokens'] > 3584
            row['selected_over_3584'] = row['selected_input_tokens'] > 3584
        message_rows.append(row)
        if (i + 1) % 512 == 0:
            print(f'CPU QA views {i+1}/{len(samples)}', flush=True)
    groups = {}
    for subset in ['design', 'audit']:
        rows = [r for r in decisions if r['partition'] == subset]
        groups[subset] = {'n': len(rows), 'candidate': sum(r['decision']['status'] == 'candidate' for r in rows),
                          'reasons': dict(Counter(r['decision']['reason'] for r in rows))}
    summary = {'scope': protocol['scope'], 'method_hash': protocol['method_hash'], 'groups': groups,
               'unique_table_source_context_readbacks': replayed, 'source_messages': len(message_rows),
               'candidate_source_messages': sum(r['status'] == 'candidate' for r in message_rows),
               'same_full_selected_context': True, 'supervision_invariant': True,
               'new_model_calls': 0, 'new_training': False, 'gpu_started': False,
               'benchmark_dev_confirmation_test_read': False, 'semantic_precision_verified': False,
               'review_cases': len(review), 'review_cases_labelled': 0, 'training_approved': False}
    if tokenizer is not None:
        budget = load(workspace / SOURCE / 'training-budget.json')
        old_sum = sum(r['original_input_tokens'] for r in message_rows)
        require(old_sum == budget['input_tokens_per_epoch'], 'Old training input token sum differs from recorded exposure')
        summary['tokenizer'] = {'files': tokenizer_identity, 'historical_input_sum_reproduced': old_sum,
                                'original_max_input_tokens': max(r['original_input_tokens'] for r in message_rows),
                                'candidate_max_input_tokens': max(r['candidate_input_tokens'] for r in message_rows),
                                'selected_max_input_tokens': max(r['selected_input_tokens'] for r in message_rows),
                                'candidate_over_3584': sum(r['candidate_over_3584'] for r in message_rows),
                                'selected_over_3584': sum(r['selected_over_3584'] for r in message_rows),
                                'input_limit': 3584, 'generation_reserve': 512,
                                'scope': 'all 4096 old sources and deterministic selected-view CPU fixtures; no target retokenization/training'}
    save(root / 'summary.json', summary)
    save(root / 'review-cases.json', {'scope': 'unlabelled single-structure audit packet; no questions/answers', 'rows': review})
    for name, rows in [('table-decisions.jsonl', decisions), ('message-audit.jsonl', message_rows)]:
        (root / name).write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows), encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, default=Path('.'))
    parser.add_argument('--root', type=Path, default=Path('runs/header-structure-cpu-20261119'))
    parser.add_argument('--stage', choices=['freeze', 'audit'], required=True)
    parser.add_argument('--tokenize', action='store_true')
    a = parser.parse_args()
    if a.stage == 'freeze':
        freeze(a.workspace.resolve(), a.root.resolve())
    else:
        audit(a.workspace.resolve(), a.root.resolve(), a.tokenize)
