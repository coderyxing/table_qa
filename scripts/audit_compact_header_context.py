"""固定训练结构规则，只比较原坐标上下文的两种无损表示；CPU，无训练。

先绑定上一轮规则、分区、每条消息和token计数。未改提示以SHA相等为
依据复用旧计数；492条改变的提示用固定真实tokenizer重新计数。不得
把表示优化写成准确率提升，也不得丢弃超预算来源。
"""
import argparse
import json
from pathlib import Path

from tableqa.column_context import declaration
from tableqa.compact_column_context import candidate_messages, expand_context, expected_matrix
from tableqa.data import digest
from scripts.audit_training_header_structure import inputs, selected_view, load, save, sha, require


CODE = ['tableqa/compact_column_context.py', 'scripts/audit_compact_header_context.py']


def freeze(workspace, root):
    parent = load(root / 'protocol.json')
    for name, expected in {**parent['code_hashes'], **parent['source_hashes']}.items():
        require(sha(workspace / name) == expected, 'Original CPU protocol changed')
    p = {'parent_method_hash': parent['method_hash'],
         'parent_artifacts': {name: sha(root / name) for name in
                              ['protocol.json', 'summary.json', 'message-audit.jsonl', 'source-partition.json']},
         'code_hashes': {name: sha(workspace / name) for name in CODE},
         'rule_config_unchanged': parent['config'],
         'scope': 'same train-only rule, lossless reference/array serialization, no target changes or training'}
    p['method_hash'] = digest(p)
    path = root / 'compact-protocol.json'
    if path.exists():
        require(load(path) == p, 'Preserve frozen compact protocol')
    else:
        save(path, p)
    print(json.dumps({'frozen': True, 'method_hash': p['method_hash']}))


def audit(workspace, root):
    p, parent = load(root / 'compact-protocol.json'), load(root / 'protocol.json')
    for name, expected in p['parent_artifacts'].items():
        require(sha(root / name) == expected, 'Parent audit artifact changed')
    for name, expected in {**p['code_hashes'], **parent['code_hashes'], **parent['source_hashes']}.items():
        require(sha(workspace / name) == expected, 'Frozen CPU code/input changed')
    samples, records, _, _ = inputs(workspace, root)
    previous = [json.loads(x) for x in (root / 'message-audit.jsonl').read_text(encoding='utf-8').splitlines()]
    require(len(previous) == 4096 and [r['source_id'] for r in previous] == [s['id'] for s in samples],
            'Parent message coverage changed')
    from scripts.check_column_context_budget import verify_tokenizer
    from transformers import AutoTokenizer
    tokroot = workspace / 'runs/hitab-extension-20261117/qa-tokenizer'
    identity = verify_tokenizer(tokroot)
    require(identity == load(root / 'summary.json')['tokenizer']['files'], 'Different tokenizer identity')
    tokenizer = AutoTokenizer.from_pretrained(tokroot, local_files_only=True)
    rows = []
    for sample, record, prior in zip(samples, records, previous):
        old = record['messages']; partial = selected_view(old, sample)
        full, d = candidate_messages(old, sample, p['rule_config_unchanged'])
        selected, ds = candidate_messages(partial, sample, p['rule_config_unchanged'])
        require(d == ds and d['status'] == prior['status'] and digest(old) == prior['original_messages_hash'],
                'Structural decision or source prompt changed')
        row = {'source_id': sample['id'], 'table_hash': digest(sample['table']), 'status': d['status'],
               'original_input_tokens': prior['original_input_tokens'],
               'verbose_input_tokens': prior['candidate_input_tokens'],
               'compact_messages_hash': digest(full), 'compact_selected_messages_hash': digest(selected),
               'training_approved': False}
        if d['status'] == 'candidate':
            declared = declaration(sample, d['context_rows'])
            payload = json.loads(full[1]['content']); partial_payload = json.loads(selected[1]['content'])
            expanded_full = expand_context(payload['declared_column_context'], payload['evidence'])
            expanded_selected = expand_context(partial_payload['declared_column_context'], partial_payload['evidence'])
            cols = [c['column'] for c in payload['evidence']['columns']]
            require(expanded_full == expanded_selected and
                    digest(expanded_full) == digest(expected_matrix(sample, declared, cols)), 'Lossless context expansion failed')
            old_payload = json.loads(old[1]['content']); payload.pop('declared_column_context')
            partial_original = json.loads(partial[1]['content']); partial_payload.pop('declared_column_context')
            require(payload == old_payload and partial_payload == partial_original,
                    'Representation change modified original evidence or question')
            require(full == candidate_messages(old, {'table': sample['table'], 'question': sample['question'], 'task': sample['task']},
                                               p['rule_config_unchanged'])[0], 'Compact message depends on supervision')
            row['compact_input_tokens'] = len(tokenizer.apply_chat_template(full, tokenize=True, add_generation_prompt=True))
            row['compact_selected_input_tokens'] = len(tokenizer.apply_chat_template(selected, tokenize=True, add_generation_prompt=True))
            row['full_context_storage'] = json.loads(full[1]['content'])['declared_column_context']['format']
            row['selected_context_storage'] = json.loads(selected[1]['content'])['declared_column_context']['format']
        else:
            require(full == old and selected == partial, 'Abstention changed messages')
            row['compact_input_tokens'] = prior['original_input_tokens']
            row['compact_selected_input_tokens'] = prior['selected_input_tokens']
        row['compact_over_3584'] = row['compact_input_tokens'] > 3584
        row['compact_selected_over_3584'] = row['compact_selected_input_tokens'] > 3584
        rows.append(row)
    summary = {'passed_lossless_readback': True, 'method_hash': p['method_hash'], 'source_records': len(rows),
               'candidate_records': sum(r['status'] == 'candidate' for r in rows),
               'original_max_input_tokens': max(r['original_input_tokens'] for r in rows),
               'verbose_max_input_tokens': max(r['verbose_input_tokens'] for r in rows),
               'compact_max_input_tokens': max(r['compact_input_tokens'] for r in rows),
               'compact_selected_max_input_tokens': max(r['compact_selected_input_tokens'] for r in rows),
               'verbose_over_3584': sum(r['verbose_input_tokens'] > 3584 for r in rows),
               'compact_over_3584': sum(r['compact_over_3584'] for r in rows),
               'compact_selected_over_3584': sum(r['compact_selected_over_3584'] for r in rows),
               'original_input_sum': sum(r['original_input_tokens'] for r in rows),
               'compact_input_sum': sum(r['compact_input_tokens'] for r in rows),
               'same_original_source_ids': True, 'records_dropped': 0, 'rule_changes': False,
               'input_limit': 3584, 'generation_reserve': 512, 'tokenizer_identity': identity,
               'new_model_calls': 0, 'new_training': False, 'gpu_started': False,
               'accuracy_gain_verified': False, 'benchmark_dev_confirmation_test_read': False,
               'scope': p['scope'], 'training_approved': False}
    save(root / 'compact-summary.json', summary)
    (root / 'compact-message-audit.jsonl').write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows), encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--workspace', type=Path, default=Path('.'))
    p.add_argument('--root', type=Path, default=Path('runs/header-structure-cpu-20261119'))
    p.add_argument('--stage', choices=['freeze', 'audit'], required=True)
    a = p.parse_args()
    if a.stage == 'freeze':
        freeze(a.workspace.resolve(), a.root.resolve())
    else:
        audit(a.workspace.resolve(), a.root.resolve())
