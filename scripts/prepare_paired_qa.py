"""从已验收的 FeTaQA 官方 QA 来源准备双视图；此入口不训练模型。"""
import argparse
import json
from collections import Counter
from pathlib import Path
from tableqa.data import read_jsonl, write_jsonl, digest
from tableqa.qa_views import paired_qa_records
from scripts.run_accuracy_study import cfg


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    samples = read_jsonl(args.base/'source-samples.jsonl')
    anchors = read_jsonl(args.base/'records.jsonl')
    if len(samples) != 4096 or len(anchors) != 4096 or len({s['id'] for s in samples}) != 4096:
        raise ValueError('Require the complete verified 4096-source anchor pool')
    records = []
    for sample, anchor in zip(samples, anchors):
        records.extend(paired_qa_records(sample, cfg(), anchor, header_only_policy='full'))
    identities = {r['training_method_hash'] for r in records}
    if len(identities) != 1:
        raise ValueError('Mixed training method identities')
    config = json.loads((args.base/'train-config.json').read_text(encoding='utf8'))
    # 原对照4096记录×2epoch；新组8192记录×1epoch，均每来源曝光两次。
    config.update(max_epochs=1, training_method_hash=next(iter(identities)))
    args.output.mkdir(parents=True, exist_ok=True)
    for filename in ['records.jsonl', 'source-samples.jsonl', 'train-config.candidate.json']:
        if (args.output/filename).exists():
            raise ValueError('Do not overwrite an existing candidate pool')
    write_jsonl(args.output/'records.jsonl', records)
    write_jsonl(args.output/'source-samples.jsonl', samples)
    (args.output/'train-config.candidate.json').write_text(json.dumps(config, indent=2), encoding='utf8')
    report = {'state': 'constructed_not_tokenizer_verified_not_trained',
              'sources': len(samples), 'records': len(records), 'source_exposure_target': 2,
              'views': dict(Counter(r['training_view'] for r in records)),
              'source_hash': digest(samples), 'anchor_records_hash': digest(anchors),
              'records_hash': digest(records), 'training_method_hash': next(iter(identities)),
              'identical_view_pairs': sum(records[i]['messages'] == records[i+1]['messages']
                                          for i in range(0, len(records), 2)),
              'teacher_chain_supervision': False, 'new_scores': None}
    (args.output/'construction-audit.json').write_text(json.dumps(report, indent=2), encoding='utf8')
    print(json.dumps(report))


if __name__ == '__main__':
    main()
