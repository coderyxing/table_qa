"""对3个已审开发案例做显式列上下文CPU回读；不产出模型预测。

三例的r0声明只是诊断夹具，不构成可推广识别器。其余97题只统计重复
父表头等审阅信号，不自动赋予表头身份，不使用参考或highlight决定坐标。
未加载tokenizer时只报告UTF-8字节变化，不声称4096预算验收通过。
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from tableqa.column_context import declaration, build_context, verify_context, attach_to_qa
from tableqa.data import digest


DIAGNOSTIC_IDS = ('11878', '17620', '1773')


def preflight(workspace, output):
    source = workspace / 'runs/teacher-contract-v3b-20261116/final-verified/fetaqa'
    inputs = {}
    def read(name):
        path = source / name; raw = path.read_bytes()
        inputs[str(path.relative_to(workspace)).replace('\\', '/')] = hashlib.sha256(raw).hexdigest()
        return [json.loads(x) for x in raw.decode('utf-8').splitlines() if x.strip()]
    samples, predictions = read('samples.jsonl'), read('baseline/predictions.jsonl')
    if (len(samples) != 100 or len(predictions) != 100 or
            len({s['id'] for s in samples}) != 100 or
            [s['id'] for s in samples] != [p['id'] for p in predictions]):
        raise ValueError('Exact original 100-question development coverage required')
    reports, prompts, signals = [], [], []
    for sample, pred in zip(samples, predictions):
        if sample['split'] != 'validation' or sample['dataset'] != pred['dataset'] or sample['dataset'] != 'fetaqa':
            raise ValueError('Original FeTaQA development only')
        headers = sample['table']['headers']; repeated = {h for h, n in Counter(headers).items() if n > 1}
        messages = pred.get('initial_messages') or []
        payload = json.loads(messages[1]['content']) if len(messages) == 2 else {}
        evidence = payload.get('evidence', {})
        signals.append({'id': sample['id'], 'duplicate_parent_headers': sorted(repeated),
                        'qa_exists': bool(messages),
                        'original_r0_visible_in_qa': any(r['row_id'] == 'r0' for r in evidence.get('rows', [])),
                        'interpretation': 'review signal only; duplicate parents do not prove first data row is a header'})
        if sample['id'] not in DIAGNOSTIC_IDS:
            continue
        original_sample_hash = digest(sample)
        declared = declaration(sample, [0])
        new = attach_to_qa(messages, sample, declared)
        candidate_payload = json.loads(new[1]['content'])
        context = candidate_payload.pop('declared_column_context')
        columns = [c['column'] for c in evidence['columns']]
        verify_context(sample, declared, columns, context)
        if candidate_payload != payload or new[0] != messages[0] or digest(sample) != original_sample_hash:
            raise ValueError('Candidate changed evidence, system prompt or source sample')
        # 反事实改变监督字段后，载荷必须逐字相同；不能只检查提示没有某个词。
        no_supervision = {k: v for k, v in sample.items() if k not in {
            'reference', 'highlighted_cells', '_supervision', 'answer_formulas', 'linked_cells'}}
        if attach_to_qa(messages, no_supervision, declared) != new:
            raise ValueError('Candidate depends on private supervision')
        reports.append({'id': sample['id'], 'sample_hash': original_sample_hash,
                        'old_messages_hash': digest(messages), 'new_messages_hash': digest(new),
                        'declaration': declared, 'declaration_scope': 'diagnostic fixture, not automatic or approved training metadata',
                        'context_source_cells': sum(len(c['source_cells']) for c in context['columns']),
                        'old_payload_utf8_bytes': len(messages[1]['content'].encode('utf-8')),
                        'candidate_payload_utf8_bytes': len(new[1]['content'].encode('utf-8')),
                        'old_payload_preserved': True, 'supervision_invariant': True,
                        'coordinate_value_readback': True, 'training_approved': False})
        prompts.append({'id': sample['id'], 'messages': new, 'declaration': declared,
                        'diagnostic_only': True, 'training_approved': False})
    if {r['id'] for r in reports} != set(DIAGNOSTIC_IDS):
        raise ValueError('Incomplete diagnostic fixtures')
    output.mkdir(parents=True, exist_ok=True)
    code_hashes = {name: hashlib.sha256((workspace / name).read_bytes()).hexdigest()
                   for name in ['tableqa/column_context.py', 'scripts/preflight_column_context.py']}
    summary = {'scope': 'original-development CPU candidate, three explicit header-row fixtures',
               'passed': True, 'diagnostic_examples': reports,
               'review_signal_summary': {'n': 100, 'duplicate_parent_header_questions': sum(bool(r['duplicate_parent_headers']) for r in signals),
                                         'note': 'a structural review count, not a header-loss error rate'},
               'new_model_calls': 0, 'new_training': False, 'confirmation_read': False, 'test_read': False,
               'default_pipeline_changed': False, 'automatic_header_detector': False,
               'real_tokenizer_budget_verified': False, 'accuracy_gain_verified': False,
               'code_hashes': code_hashes,
               'input_files': inputs, 'candidate_method_hash': digest({'protocol': 'declared-column-context-v1',
                   'code_hashes': code_hashes, 'message_hashes': [r['new_messages_hash'] for r in reports],
                   'fixtures': [r['declaration'] for r in reports], 'scope': 'diagnostic-only-three-cases'})}
    (output / 'report.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (output / 'candidate-prompts.jsonl').write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in prompts), encoding='utf-8')
    (output / 'structural-review-signals.json').write_text(json.dumps(signals, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'passed': True, 'examples': len(reports), 'review_signals': summary['review_signal_summary']}))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--workspace', type=Path, default=Path('.'))
    p.add_argument('--output', type=Path, default=Path('runs/column-context-candidate-20261119'))
    a = p.parse_args()
    preflight(a.workspace.resolve(), a.output.resolve())
