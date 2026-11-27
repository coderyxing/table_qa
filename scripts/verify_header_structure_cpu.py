"""独立回读训练侧CPU产物；检查复用token计数的消息SHA确实一致。

只验证本轮冻结来源与CPU结果，不把结构候选或单AI观察升级为人审
真值。不调用tokenizer或生成模型，不读任何基准评测划分。
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import zipfile

from tableqa.data import digest, table_fingerprint
from tableqa.compact_column_context import candidate_messages
from scripts.audit_training_header_structure import inputs, selected_view, load, sha, require, save
from scripts.check_column_context_budget import verify_tokenizer


def rows(path):
    return [json.loads(x) for x in path.read_text(encoding='utf-8').splitlines() if x.strip()]


def verify(workspace, root):
    protocol, compact = load(root / 'protocol.json'), load(root / 'compact-protocol.json')
    for item in [protocol, compact]:
        unhashed = dict(item); expected = unhashed.pop('method_hash')
        require(digest(unhashed) == expected, 'Protocol method hash mismatch')
    for name, expected in {**protocol['source_hashes'], **protocol['code_hashes'], **compact['code_hashes']}.items():
        require(sha(workspace / name) == expected, 'Frozen source/code changed: ' + name)
    for name, expected in compact['parent_artifacts'].items():
        require(sha(root / name) == expected, 'Parent CPU artifact changed: ' + name)
    samples, records, tables, partition = inputs(workspace, root)
    old_rows, new_rows = rows(root / 'message-audit.jsonl'), rows(root / 'compact-message-audit.jsonl')
    require(len(old_rows) == len(new_rows) == len(records) == 4096, 'Missing source audit records')
    reused, changed = 0, 0
    for s, record, old, new in zip(samples, records, old_rows, new_rows):
        require(s['id'] == old['source_id'] == new['source_id'] and digest(s['table']) == old['table_hash'] == new['table_hash'],
                'Source order or table identity mismatch')
        full, decision = candidate_messages(record['messages'], s, protocol['config'])
        partial = selected_view(record['messages'], s)
        selected, _ = candidate_messages(partial, s, protocol['config'])
        require(decision['status'] == old['status'] == new['status'] and
                digest(full) == new['compact_messages_hash'] and digest(selected) == new['compact_selected_messages_hash'],
                'Compact prompt readback mismatch')
        if decision['status'] == 'abstain':
            # 原审计的计数复用前提在此逐条独立检查，包含固定选行消息。
            require(digest(full) == old['original_messages_hash'] and
                    digest(selected) == old['selected_messages_hash'] and
                    new['compact_input_tokens'] == old['original_input_tokens'] and
                    new['compact_selected_input_tokens'] == old['selected_input_tokens'],
                    'Reused token counts are not bound to identical messages')
            reused += 1
        else:
            changed += 1
    decisions = rows(root / 'table-decisions.jsonl')
    require(len(decisions) == len(tables) == 3977 and
            {r['table_hash'] for r in decisions} == set(tables), 'Missing or duplicated table decisions')
    packet, review = load(root / 'review-cases.json'), load(root / 'structure-single-ai-review.json')
    require(review['packet_hash'] == digest(packet) and len(packet['rows']) == len(review['rows']) == 60,
            'Structure review packet binding differs')
    packet_index = {r['table_hash']: r for r in packet['rows']}
    require(len(packet_index) == 60, 'Repeated review table')
    for label in review['rows']:
        item = packet_index[label['table_hash']]
        require(label['packet_case_hash'] == digest(item) and partition['table_partitions'][label['table_hash']] == 'audit',
                'Review is unbound or belongs to rule design')
        require(label['human_reviewed'] is False and label['independent_blind_review'] is False and
                label['training_approved'] is False, 'Review scope changed')
    for stratum, expected in review['summary'].items():
        labels = [r for r in review['rows'] if r['stratum'] == stratum]
        require(expected == {'n': len(labels), 'labels': dict(Counter(r['label'] for r in labels))}, 'Review summary differs')
    summary, latest = load(root / 'summary.json'), load(root / 'compact-summary.json')
    require(latest['candidate_records'] == changed == 492 and reused == 3604 and
            latest['original_input_sum'] == sum(r['original_input_tokens'] for r in new_rows) == 4084154 and
            latest['compact_input_sum'] == sum(r['compact_input_tokens'] for r in new_rows) == 4099843,
            'Input exposure accounting differs')
    require(latest['compact_over_3584'] == sum(r['compact_input_tokens'] > 3584 for r in new_rows) == 0 and
            latest['compact_selected_over_3584'] == sum(r['compact_selected_input_tokens'] > 3584 for r in new_rows) == 0,
            'Budget failure discarded or misreported')
    require(verify_tokenizer(workspace / 'runs/hitab-extension-20261117/qa-tokenizer') == summary['tokenizer']['files'] == latest['tokenizer_identity'],
            'Tokenizer identity changed')
    unchanged = {}
    with zipfile.ZipFile(workspace / 'runs/development-offline-diagnosis-20261119/evidence.zip') as z:
        for name in ['tableqa/representation.py', 'tableqa/accuracy_repair.py', 'tableqa/row_abstracts.py',
                     'tableqa/inference.py', 'tableqa/core.py', 'tableqa/data.py', 'tableqa/training.py']:
            require(z.read(name) == (workspace / name).read_bytes(), 'Default pipeline file changed: ' + name)
            unchanged[name] = sha(workspace / name)
    log = (root / 'final-tests.log').read_text(encoding='utf-8-sig')
    require(bool(re.search(r'Ran 91 tests', log)) and log.rstrip().endswith('OK'), 'Tests not fully passed')
    result = {'passed': True, 'source_records': 4096, 'source_tables': 3977,
              'rule_design_tables': 3221, 'structure_audit_tables': 756,
              'candidate_tables': 478, 'changed_prompts_retokenized': changed,
              'unchanged_prompts_hash_matched_for_token_reuse': reused,
              'full_and_selected_context_cpu_readback': True,
              'compact_over_budget_sources': 0, 'sources_dropped': 0,
              'single_AI_review_cases': 60, 'human_or_independent_review': False,
              'tests_passed': 91, 'default_pipeline_files_unchanged': unchanged,
              'new_model_calls': 0, 'new_training': False, 'gpu_started': False,
              'benchmark_dev_confirmation_test_read': False, 'accuracy_gain_verified': False,
              'method_hash': compact['method_hash'], 'verifier_sha256': sha(Path(__file__))}
    save(root / 'verification.json', result)
    print(json.dumps({k: v for k, v in result.items() if k != 'default_pipeline_files_unchanged'}, ensure_ascii=False))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--workspace', type=Path, default=Path('.'))
    p.add_argument('--root', type=Path, default=Path('runs/header-structure-cpu-20261119'))
    a = p.parse_args()
    verify(a.workspace.resolve(), a.root.resolve())
