"""原开发100题计算/多分问待审清单；词语命中只用于排队，不判错或改答案。"""
import json
import re
from collections import Counter
from pathlib import Path

from tableqa.data import digest


def inspect_public(question, preparation, prediction):
    """只接收问题、已绑定计划与实际QA；不读取参考、标注或完整样本。"""
    cues = {}
    for name, pattern in {
        'quantity': r'\b(how many|how often|total|overall|number of)\b',
        'multipart': r'\b(and|respectively|respectfully)\b',
        'temporal_scope': r'\b(before|after|between|from|since|begin|end)\b',
        'comparison': r'\b(highest|largest|most|least|top|better|majority|margin)\b',
    }.items():
        cues[name] = [m.group(0) for m in re.finditer(pattern, question, re.I)]
    messages = prediction.get('initial_messages') or []
    payload = json.loads(messages[1]['content']) if messages else {}
    evidence = payload.get('evidence', {})
    operations = preparation.get('operations', [])
    aggregations = [{'step': i, 'by': op.get('by', []), 'aggregations': op['aggregations']}
                    for i, op in enumerate(operations) if op['op'] == 'group_aggregate']
    flags = []
    if preparation['status'] == 'prepared' and cues['quantity'] and not aggregations:
        flags.append('QUANTITY_WITHOUT_PROGRAM_AGGREGATE_REVIEW')
    if cues['multipart']:
        flags.append('MULTIPART_COVERAGE_REVIEW')
    if cues['temporal_scope']:
        flags.append('TEMPORAL_DOMAIN_REVIEW')
    return {'question': question, 'cues': cues, 'flags': flags,
            'status': prediction['status'], 'aggregations': aggregations,
            'operations': operations, 'actual_qa_evidence': evidence,
            'qa_row_count': len(evidence.get('rows', [])), 'answer': prediction['answer'],
            'semantic_error': None,
            'interpretation': 'review queue only; stored totals and QA-side computation can be legitimate'}


def main():
    root = Path(__file__).resolve().parents[1]
    samples_file = root/'runs/teacher-contract-v3b-20261116/final-verified/fetaqa/samples.jsonl'
    predictions_file = root/'runs/header-qa-development-execution-20261119/baseline-predictions.jsonl'
    plan_dir = root/'runs/accuracy-repair-goal-20261113/development-fetaqa-verified/development/fetaqa/R2/plan'
    def lines(path):
        return [json.loads(x) for x in path.read_text(encoding='utf-8').splitlines()]
    samples, predictions = lines(samples_file), lines(predictions_file)
    def index(items):
        result = {x['id']: x for x in items}
        if len(result) != len(items):
            raise ValueError('Duplicate identities')
        return result
    sample_index, prediction_index = index(samples), index(predictions)
    records = [json.loads(p.read_text(encoding='utf-8')) for p in sorted(plan_dir.glob('*.json'))]
    preparations = index([r['preparation'] for r in records])
    if not (len(samples) == 100 and sample_index.keys() == prediction_index.keys() == preparations.keys()):
        raise ValueError('Incomplete original development coverage')
    rows = []
    for record in records:
        prep = record['preparation']; sample = sample_index[prep['id']]; pred = prediction_index[prep['id']]
        if sample['split'] not in ('dev', 'validation') or sample['dataset'] != 'fetaqa':
            raise ValueError('Only original FeTaQA development allowed')
        if record['sample_hash'] != digest(sample) or pred['common_preparation_hash'] != digest(prep):
            raise ValueError('Broken source binding')
        row = inspect_public(sample['question'], prep, pred)
        row.update(id=sample['id'], sample_hash=digest(sample), preparation_hash=digest(prep),
                   prediction_hash=digest(pred))
        rows.append(row)
    counts = Counter(flag for row in rows for flag in row['flags'])
    report = {'n': len(rows), 'prepared': sum(prep['status'] == 'prepared' for prep in preparations.values()),
              'plans_with_aggregation': sum(bool(r['aggregations']) for r in rows),
              'review_flags_overlapping': dict(counts), 'new_model_calls': 0,
              'reference_based_judgment': False, 'semantic_error_count': None,
              'scope': 'original development only; no confirmation/test; no new predictions', 'rows': rows}
    output = root/'runs/fetaqa-computation-review-20261119'
    output.mkdir(parents=True, exist_ok=True)
    (output/'review-queue.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k != 'rows'}, ensure_ascii=False))


if __name__ == '__main__':
    main()
