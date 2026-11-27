"""原HiTab开发100题+哈希固定train100题的CPU输入预算，不访问确认/test。"""
import argparse
from collections import Counter
from pathlib import Path

from tableqa.budget_rescue import route, initial_messages
from tableqa.schema_preview import choose, preview_messages
from tableqa.data import digest, read_jsonl, table_fingerprint
from scripts.run_accuracy_study import cfg
from scripts.run_fixed_context_qa import save, load, sha, require


def main(workspace, output):
    from transformers import AutoTokenizer
    require(not output.exists(), 'Preserve previous preview preflight')
    cache = workspace/'runs/hitab-extension-20261117/teacher-tokenizer'
    for name, entry in load(cache/'verification.json')['files'].items():
        require(sha(cache/name) == entry['sha256'], 'Teacher tokenizer differs')
    tok = AutoTokenizer.from_pretrained(str(cache), local_files_only=True, trust_remote_code=False)
    dev_path = workspace/'runs/hitab-teacher-context-v3-20261118/final-verified/samples.jsonl'
    train_path = workspace/'runs/hitab-official-qa-candidate-20261118/sources.jsonl'
    dev, train_pool = read_jsonl(dev_path), read_jsonl(train_path)
    require(len(dev) == 100 and all(s['split'] == 'train' for s in train_pool), 'Original sources differ')
    dev_ids = {s['table_id'] for s in dev};dev_fp = {table_fingerprint(s['table']) for s in dev}
    require(not dev_ids & {s['table_id'] for s in train_pool}, 'Training/dev table IDs overlap')
    require(not dev_fp & {table_fingerprint(s['table']) for s in train_pool}, 'Training/dev table fingerprints overlap')
    train = sorted(train_pool, key=lambda s: digest(['schema-preview-pilot-20261123', s['dataset'], s['id']]))[:100]
    rows, groups = [], {}
    for name, samples in [('original_dev', dev), ('train_pilot', train)]:
        counts = Counter()
        for sample in samples:
            first = route(sample, cfg(), tok)
            counts['original_fits'] += first['original_tokens'] <= 3584
            counts['lossless_compact_recovered'] += first['branch'] == 'compact'
            record = {'group': name, 'id': sample['id'], 'source_hash': digest(sample),
                      'original_route': first, 'preview': None}
            # 预算内与已有可逆压缩能恢复的题不再引入有损模型视图。
            if first['original_tokens'] > 3584 and first['branch'] != 'compact':
                candidate = choose(sample, cfg(), tok)
                record['preview'] = candidate
                if candidate['action'] == 'preview':
                    counts['schema_preview_fits'] += 1
                    record['plan_messages'] = preview_messages(initial_messages(sample, cfg()),
                        sample['_hitab']['raw_width'], candidate['maximum_rows'])
                else:
                    counts['still_over_budget'] += 1
            rows.append(record)
        groups[name] = {'n_questions': len(samples), 'n_tables': len({table_fingerprint(s['table']) for s in samples}),
                        **dict(counts)}
    report = {'groups': groups, 'new_model_calls': 0, 'training': False,
              'confirmation_used': False, 'test_used': False, 'accuracy_improvement_proven': False,
              'semantic_plan_quality_verified': False,
              'source_sha256': {str(dev_path.relative_to(workspace)): sha(dev_path),
                                str(train_path.relative_to(workspace)): sha(train_path)},
              'rows_hash': digest(rows), 'source_files': {
                  f: sha(workspace/f) for f in ['tableqa/schema_preview.py', 'scripts/preflight_schema_preview.py']}}
    output.mkdir(parents=True);save(output/'report.json', report);save(output/'routes.json', rows)
    print(report['groups'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, default=Path('.'))
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args();main(args.workspace.resolve(), args.output.resolve())
