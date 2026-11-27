"""CPU审计原开发轨迹与合成课程，输出新目录，不改历史分数或推理配置。

运行方式：python -m scripts.audit_evidence_visibility --output runs/新目录。
此入口不导入模型运行器，不连接服务器，也不读取确认/test划分。
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from tableqa.evidence_visibility import inspect_preparation
from tableqa.readout_audit import audit


def load_lines(path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    # 只创建全新输出，防止将事后复核覆盖为历史验收结果。
    args.output.mkdir(parents=True, exist_ok=False)
    inputs = {}

    def read(path):
        inputs[str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
        return json.loads(path.read_text(encoding='utf-8'))

    def lines(path):
        inputs[str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
        return load_lines(path)

    real = []; summaries = {}
    for dataset in ('wikitq', 'tabfact', 'fetaqa', 'hitab'):
        if dataset == 'hitab':
            records = lines(Path('runs/hitab-teacher-context-v3-20261118/final-verified/baseline-preparations.jsonl'))
        else:
            if dataset == 'fetaqa':
                root = Path('runs/accuracy-repair-goal-20261113/development-fetaqa-verified/development/fetaqa/R2/plan')
            else:
                root = Path('runs/accuracy-repair-goal-20261113/completed-512-artifacts-20261115/development') / dataset / 'R2/plan'
            records = [read(p)['preparation'] for p in sorted(root.glob('*.json'))]
        if len(records) != 100 or len({r['id'] for r in records}) != 100:
            raise ValueError(f'{dataset}: expected all 100 unique original preparations')
        results = [{'dataset': dataset, 'id': r['id'], **inspect_preparation(r)} for r in records]
        real.extend(results)
        summaries[dataset] = {
            'total_original_questions': len(results),
            'prepared': sum(r['status'] == 'prepared' for r in results),
            'upstream_failure_retained': sum(r['status'] != 'prepared' for r in results),
            'predicate_recheck_data_missing': sum(r.get('predicate_recheck_data_missing', False) for r in results),
            'count_rows_aggregation': sum(r.get('has_count_rows_aggregation', False) for r in results),
            'empty_final_evidence': sum(r.get('empty_final_evidence', False) for r in results)}
    synthetic = []
    for label, root in [('training', Path('runs/readout-curriculum-cpu-v2-20261123')),
                        ('probe', Path('runs/readout-heldout-probe-20261123'))]:
        records = lines(root / 'records.jsonl'); construction = lines(root / 'construction-audit.jsonl')
        if len(records) != len(construction):
            raise ValueError('Incomplete construction audit')
        for record, built in zip(records, construction):
            if record['id'] != built['id']:
                raise ValueError('Construction identity mismatch')
            reason = None
            try:
                audit(record, built['family'])
            except ValueError as exc:
                reason = str(exc)
            synthetic.append({'partition': label, 'id': record['id'], 'family': built['family'],
                              'visible_audit_passed': reason is None, 'rejection_reason': reason})
    summary = {
        'scope': 'posthoc structural audit, not question-semantic judgment or independent replay',
        'real_original_development': summaries,
        'synthetic_rejections': dict(Counter(r['partition'] for r in synthetic if not r['visible_audit_passed'])),
        'historical_primary_scores_and_denominators_unchanged': True,
        'automatic_plan_rejections': 0, 'new_model_calls': 0, 'training_approved': False,
        'interpretation': 'A missing predicate column limits independent QA rechecking; it does not prove an incorrect execution or answer.'}
    for name, rows in [('real-cases.jsonl', real), ('synthetic-cases.jsonl', synthetic)]:
        (args.output / name).write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows), encoding='utf-8')
    for name, value in [('summary.json', summary), ('input-sha256.json', inputs)]:
        (args.output / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
