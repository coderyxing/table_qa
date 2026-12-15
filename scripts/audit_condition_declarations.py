"""开发侧声明审计：区分输入/输出范围见证，不自动修正声明或计划。"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from tableqa.contracts import input_row_ids
from tableqa.core import ExecutionError, TableState, run_plan


def audit_one(sample, declaration):
    """只读取公开问题和原表；独立操作见证不代表真实前缀或题意正确。"""
    if (sample['dataset'], sample['id']) != (declaration['dataset'], declaration['id']):
        raise ValueError('Declaration source mismatch')
    state = TableState.from_table(sample['table'])
    original = input_row_ids(state)
    records = []
    for condition in declaration.get('conditions', []):
        operation = condition['operation']
        supplied = declaration.get('row_domains', {}).get(condition['id'])
        valid = (isinstance(supplied, list) and all(isinstance(r, str) and r in original for r in supplied)
                 and len(supplied) == len(set(supplied)))
        quote = condition.get('quote')
        span = condition.get('question_span')
        quote_valid = (isinstance(span, list) and len(span) == 2 and all(type(i) is int for i in span)
                       and 0 <= span[0] < span[1] <= len(sample['question'])
                       and sample['question'][span[0]:span[1]] == quote)
        row = {'condition_id': condition['id'], 'operation': operation,
               'quote': quote, 'quote_span_valid': quote_valid,
               'after': condition.get('after', []), 'declared_rows': supplied,
               'domain_valid': valid, 'declaration_unresolved': bool(declaration.get('unresolved')),
               'input_match_on_original': valid and set(supplied) == original,
               'output_match_on_original': None, 'output_rows_on_original': None,
               'isolated_execution_error': None}
        try:
            output, _ = run_plan(state, [operation], dependency=False, evidence=True)
            actual = input_row_ids(output)
            row['output_rows_on_original'] = sorted(actual)
            row['output_match_on_original'] = valid and set(supplied) == actual
        except (ExecutionError, KeyError, TypeError, ValueError, IndexError) as exc:
            row['isolated_execution_error'] = f'{type(exc).__name__}: {exc}'
        row['output_only_witness'] = (row['output_match_on_original'] is True
                                      and not row['input_match_on_original'])
        row['semantic_correctness'] = 'not_proven'
        records.append(row)
    # 仅绑定公开输入；不将参考答案、highlighted_cells或私有标签送入审计函数。
    public = {'question': sample['question'], 'table': sample['table']}
    return {'dataset': sample['dataset'], 'id': sample['id'],
            'public_input_sha256': hashlib.sha256(json.dumps(public, sort_keys=True,
                ensure_ascii=False, allow_nan=False).encode()).hexdigest(),
            'conditions': records, 'automatic_corrections': 0}


def build(samples, declarations):
    """强制来源全覆盖、无重复；不得静默跳过缺声明的题。"""
    keys = [(s['dataset'], s['id']) for s in samples]
    dkeys = [(s['dataset'], s['id']) for s in declarations]
    if len(set(keys)) != len(keys) or len(set(dkeys)) != len(dkeys) or set(keys) != set(dkeys):
        raise ValueError('Unique full-coverage declaration sources required')
    indexed = dict(zip(dkeys, declarations))
    cases = [audit_one(s, indexed[k]) for s, k in zip(samples, keys)]
    conditions = [c for case in cases for c in case['conditions']]
    summary = {'questions': len(cases), 'conditions': len(conditions),
               'unresolved_questions': sum(bool(d.get('unresolved')) for d in declarations),
               'conditions_by_operation': dict(Counter(c['operation']['op'] for c in conditions)),
               'new_model_calls': 0, 'automatic_corrections': 0, 'configuration_frozen': False,
               'scope': 'development_declarations; isolated original-table witnesses only'}
    for field in ('quote_span_valid', 'domain_valid', 'input_match_on_original',
                  'output_match_on_original', 'output_only_witness'):
        summary[field] = sum(c[field] is True for c in conditions)
    summary['empty_declared_domains'] = sum(c['declared_rows'] == [] for c in conditions)
    summary['isolated_execution_errors'] = sum(c['isolated_execution_error'] is not None for c in conditions)
    return summary, cases


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--samples', type=Path, required=True)
    parser.add_argument('--declarations', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    def load(path):
        return [json.loads(s) for s in path.read_text(encoding='utf-8').splitlines() if s.strip()]
    summary, cases = build(load(args.samples), load(args.declarations))
    summary['source_sha256'] = {str(p): hashlib.sha256(p.read_bytes()).hexdigest()
                                for p in (args.samples, args.declarations)}
    args.output.mkdir(parents=True)
    (args.output/'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    (args.output/'cases.jsonl').write_text(''.join(json.dumps(c, ensure_ascii=False)+'\n' for c in cases), encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False))
