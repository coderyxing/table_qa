"""从固定原试采及完整签认中导出执行后QA记录，只做CPU数据验收。

选择清单必须先冻结，旧QA分数不参与导出。所有选中题均保留结果，
缺少审核直接失败；本入口没有训练、GPU推理、扩采或修改默认配置功能。
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from tableqa.data import digest
from tableqa.executed_qa_training import METHOD, build_records


def main(args):
    if args.output.exists():
        raise ValueError('Preserve previous exported records; choose a new output directory')
    selection = json.loads(args.selection.read_text(encoding='utf-8'))
    if selection.get('method') != METHOD:
        raise ValueError('Selection belongs to another QA method')
    # 已冻结的原来源必须仍逐字一致，不能把同题的另一个计划换进审核。
    for name, expected in selection['input_sha256'].items():
        if hashlib.sha256(Path(name).read_bytes()).hexdigest() != expected:
            raise ValueError(f'Frozen source changed: {name}')
    ids = selection['selected_ids']
    if len(set(ids)) != len(ids) or len(ids) != selection['attempted']:
        raise ValueError('Selection needs distinct attempted source IDs')
    sources = json.loads((args.source_run / 'samples.json').read_text(encoding='utf-8'))
    chosen = [s for s in sources if s['dataset'] == args.dataset and s['id'] in set(ids)]
    if len(chosen) != len(ids):
        raise ValueError('Frozen selected sources are not fully available')
    if str(args.source_run / 'samples.json') not in selection['input_sha256']:
        raise ValueError('Selected source pool is not SHA-bound')
    selected_keys = {(s['dataset'], s['id']) for s in chosen}
    preparations = []
    for path in sorted((args.source_run / 'results').glob('*.json')):
        blob = json.loads(path.read_text(encoding='utf-8'))
        prep = blob['preparation']
        key = prep['dataset'], prep['id']
        if key not in selected_keys:
            continue
        if str(path) not in selection['input_sha256']:
            raise ValueError('Selected plan is not SHA-bound')
        source = next(s for s in chosen if (s['dataset'], s['id']) == key)
        if blob['sample_hash'] != digest(source):
            raise ValueError('Preparation source binding differs')
        preparations.append(prep)
    reviews = [json.loads(s) for s in args.reviews.read_text(encoding='utf-8').splitlines() if s.strip()]
    rows, outcomes = build_records(chosen, preparations, reviews)
    counts = Counter(r['decision'] for r in outcomes)
    report = {'method': METHOD, 'dataset': args.dataset, 'attempted_distinct_sources': len(chosen),
              'outcome_counts': dict(counts), 'records': len(rows), 'records_hash': digest(rows),
              'reviewer_types': dict(Counter(r['reviewer_type'] for r in rows)),
              'old_qa_predictions_or_scores_used_to_select': False, 'new_model_calls': 0,
              'teacher_chain_approvals': 0, 'original_chain_gate_changed': False,
              'gpu_training_started': False, 'expansion_allowed': False,
              'selection_sha256': hashlib.sha256(args.selection.read_bytes()).hexdigest(),
              'reviews_sha256': hashlib.sha256(args.reviews.read_bytes()).hexdigest(),
              'source_sha256': {name: hashlib.sha256(Path(name).read_bytes()).hexdigest() for name in
                                ('tableqa/executed_qa_training.py', 'scripts/build_executed_qa_records.py')}}
    args.output.mkdir(parents=True)
    for name, values in [('records.jsonl', rows), ('outcomes.jsonl', outcomes)]:
        (args.output / name).write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in values), encoding='utf-8')
    (args.output / 'verification.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-run', type=Path, required=True)
    parser.add_argument('--selection', type=Path, required=True)
    parser.add_argument('--reviews', type=Path, required=True)
    parser.add_argument('--dataset', choices=('wikitq', 'tabfact'), default='wikitq')
    parser.add_argument('--output', type=Path, required=True)
    main(parser.parse_args())
