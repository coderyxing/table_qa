"""真实 tokenizer 的双视图预检；仅 CPU，不加载模型权重。"""
import argparse
import importlib.util
import json
from pathlib import Path
from collections import Counter
from transformers import AutoTokenizer
from tableqa.data import read_jsonl, digest, table_fingerprint
from tableqa.training import prepare_training_data
from scripts.run_accuracy_study import cfg, source_hash


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, required=True)
    p.add_argument('--anchor', type=Path, required=True)
    p.add_argument('--repair', type=Path, required=True)
    p.add_argument('--prior', type=Path, required=True)
    args = p.parse_args()
    # 新数据构造器独立冻结，复用旧已验收训练库，不覆盖旧冻结源码。
    spec = importlib.util.spec_from_file_location('tableqa.qa_views', args.root/'entry/qa_views.py')
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    samples = read_jsonl(args.root/'source-samples.jsonl')
    records = read_jsonl(args.root/'records.jsonl')
    anchor_samples = read_jsonl(args.anchor/'source-samples.jsonl')
    anchors = read_jsonl(args.anchor/'records.jsonl')
    if digest(samples) != digest(anchor_samples) or len(samples) != 4096:
        raise ValueError('Changed source pool')
    rebuilt = [r for s, a in zip(samples, anchors)
               for r in module.paired_qa_records(s, cfg(), a, header_only_policy='full')]
    if digest(rebuilt) != digest(records):
        raise ValueError('Records do not exactly reconstruct from official anchors')
    excluded_ids, excluded_fp = set(), set()
    for phase, base in [('development', args.repair), ('fresh-confirmation', args.repair),
                        ('confirmation', args.prior)]:
        for ds in ['wikitq', 'tabfact', 'fetaqa']:
            for s in read_jsonl(base/phase/ds/'samples.jsonl'):
                excluded_ids.add(s['table_id']); excluded_fp.add(table_fingerprint(s['table']))
    for s in samples:
        if s['table_id'] in excluded_ids or table_fingerprint(s['table']) in excluded_fp:
            raise ValueError('Training source overlaps used evaluation table')
    config = json.loads((args.root/'train-config.candidate.json').read_text())
    tokenizer = AutoTokenizer.from_pretrained(config['model'], local_files_only=True)
    encoded, audit = prepare_training_data(config, records, tokenizer)
    original_config = json.loads((args.anchor/'train-config.json').read_text())
    _, original = prepare_training_data(original_config, anchors, tokenizer)
    max_input = max(sum(x == -100 for x in r['labels']) for r in encoded)
    max_target = max(sum(x != -100 for x in r['labels']) for r in encoded)
    if max_input > 3584 or max_target > 512:
        raise ValueError('Input or target budget exceeded')
    if len(encoded) != 8192 or len(audit['source_exposure']) != 4096:
        raise ValueError('Changed data coverage')
    if Counter(x['record_exposures'] for x in audit['source_exposure']) != {2: 4096}:
        raise ValueError('Unexpected source exposure')
    if audit['target_tokens_by_kind'] != {k: v*2 for k, v in original['target_tokens_by_kind'].items()}:
        raise ValueError('Total supervised tokens differ from two baseline epochs')
    report = {'passed': True, 'scope': 'CPU data/tokenizer/exposure only; not training or accuracy',
              'source_hash': source_hash(), 'records_hash': digest(records),
              'max_input': max_input, 'max_target': max_target,
              'expected_optimizer_steps': len(encoded)//16,
              'baseline_epochs': 2, 'candidate_epochs': 1,
              'budget': audit, 'baseline_budget': original}
    (args.root/'tokenizer-preflight.json').write_text(json.dumps(report, indent=2), encoding='utf8')
    print(json.dumps({k: v for k, v in report.items() if k not in {'budget', 'baseline_budget'}}))


if __name__ == '__main__':
    main()
