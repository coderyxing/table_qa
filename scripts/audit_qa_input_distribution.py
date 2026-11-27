"""核对保留S0的训练行域与原开发QA行域，不读答案作选择、不运行GPU。

来源身份使用原样本hash核对，行域使用稳定row_id核对；这不等于
重新认证所有单元格或推断错误的因果来源。输出目录必须全新。
"""
import argparse
import hashlib
import json
from pathlib import Path
import statistics

from tableqa.data import digest


def main(output):
    output.mkdir(parents=True, exist_ok=False)
    manifest = {}; groups = {}

    def lines(path):
        raw = path.read_bytes()
        manifest[str(path)] = hashlib.sha256(raw).hexdigest()
        return [json.loads(s) for s in raw.decode('utf-8').splitlines() if s.strip()]

    for dataset in ('wikitq', 'tabfact', 'fetaqa', 'hitab'):
        if dataset == 'wikitq':
            root = Path('runs/accuracy-repair-goal-20261113/completed-512-artifacts-20261115/official-qa-sft/wikitq')
        elif dataset == 'hitab':
            root = Path('runs/hitab-official-qa-candidate-20261118')
        else:
            root = Path('runs/accuracy-qa-scale-4096-20261115/frozen-inputs') / dataset
        records = lines(root / 'records.jsonl')
        sources = lines(root / ('sources.jsonl' if dataset == 'hitab' else 'source-samples.jsonl'))
        expected = 512 if dataset in ('wikitq', 'hitab') else 4096
        if len(records) != len(sources) or len(records) != expected:
            raise ValueError('Incomplete selected training sources')
        shapes = []
        for record, source in zip(records, sources):
            if (record['id'] != source['id'] or record['split'] != 'train' or source['split'] != 'train'
                    or record['source_sample_hash'] != digest(source) or record.get('teacher_chain_supervision', False)):
                raise ValueError('Training source identity or supervision type differs')
            rows = json.loads(record['messages'][1]['content'])['evidence']['rows']
            if [r['row_id'] for r in rows] != [f'r{i}' for i in range(len(source['table']['rows']))]:
                raise ValueError('Training QA does not preserve the original row domain')
            shapes.append(len(rows))
        path = (Path('runs/hitab-teacher-context-v3-20261118/final-verified/baseline.jsonl')
                if dataset == 'hitab' else Path('runs/teacher-contract-v3b-20261116/final-verified') / dataset / 'baseline/predictions.jsonl')
        dev = lines(path)
        if len(dev) != 100 or len({r['id'] for r in dev}) != 100:
            raise ValueError('Expected the entire original development group')
        # 每题仅取首次实际QA；上游失败仍在100题总数，不构造替代输入。
        inputs = [json.loads(next(t for t in r['generation_trace'] if t['phase'] == 'qa')['messages'][1]['content'])
                  for r in dev if any(t['phase'] == 'qa' for t in r.get('generation_trace', []))]
        groups[dataset] = {
            'official_training_records': expected, 'official_training_all_source_row_ids_preserved': expected,
            'training_derived_group_row_records': 0, 'training_median_evidence_rows': statistics.median(shapes),
            'original_development_questions': 100, 'development_with_qa_input': len(inputs),
            'development_with_derived_group_rows': sum(any(r['row_id'].startswith('g') for r in p['evidence']['rows']) for p in inputs),
            'development_empty_evidence_inputs': sum(not p['evidence']['rows'] for p in inputs),
            'development_median_evidence_rows': statistics.median(len(p['evidence']['rows']) for p in inputs)}
    report = {'scope': 'input shape and source identity only; targets and answers not used in analysis',
              'groups': groups, 'new_model_calls': 0, 'causal_effect_proven': False, 'default_changed': False,
              'conclusion': 'All retained S0 adapters train on original row domains; executed QA sometimes uses derived groups/empty sets. This is a measurable distribution difference, not proof of its causal contribution.'}
    for name, value in [('report.json', report), ('input-sha256.json', manifest)]:
        (output / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    main(parser.parse_args().output)
