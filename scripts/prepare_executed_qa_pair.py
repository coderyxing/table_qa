"""准备同来源QA表示训练对照，仅CPU，不启动训练或推理。

共同512条原官方答案监督；追加同49个已审核来源。控制追加全表QA，
候选追加执行后QA，目标完全相同。两组使用相同来源顺序和补齐曝光，
并核对真实tokenizer的答案token，不声称输入计算量相等。
"""
import argparse
from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path

from tableqa.accuracy_repair import official_qa_record
from tableqa.accuracy_training import preflight_record
from tableqa.data import digest
from tableqa.executed_qa_training import build_records
from tableqa.training import prepare_training_data
from scripts.run_accuracy_study import cfg


def prepare(output, tokenizer):
    if output.exists():
        raise ValueError('Use a new output directory; previous preparations must be preserved')
    inputs = {}

    def load(path, line_format=False):
        raw = path.read_bytes(); inputs[str(path)] = hashlib.sha256(raw).hexdigest()
        return ([json.loads(s) for s in raw.decode('utf-8').splitlines() if s.strip()]
                if line_format else json.loads(raw))

    old = Path('runs/r2-training-pilot-execution-20261123/final-verified')
    pool = load(old / 'samples.json')
    sources = [s for s in pool if s['dataset'] == 'wikitq']
    selection = load(Path('runs/executed-qa-review-20261124/full100-selection.json'))
    if {s['id'] for s in sources} != set(selection['selected_ids']) or selection['attempted'] != 100:
        raise ValueError('Full original100 selection differs')
    for name, expected in selection['input_sha256'].items():
        if hashlib.sha256(Path(name).read_bytes()).hexdigest() != expected:
            raise ValueError('Frozen source changed: ' + name)
    plans = []
    for path in sorted((old / 'results').glob('*.json')):
        blob = load(path)
        if blob['preparation']['dataset'] == 'wikitq':
            source = next(s for s in sources if s['id'] == blob['preparation']['id'])
            if blob['sample_hash'] != digest(source):
                raise ValueError('Plan sample binding differs')
            plans.append(blob['preparation'])
    reviews = load(Path('runs/executed-qa-review-20261124/full100-bound-reviews.jsonl'), True)
    executed, outcomes = build_records(sources, plans, reviews)
    if len(sources) != 100 or len(executed) != 49:
        raise ValueError('The registered100-source review and49 accepted QA records must remain unchanged')
    by_id = {s['id']: s for s in sources}
    full = [official_qa_record(by_id[r['id']], cfg()) for r in executed]
    original = Path('runs/accuracy-repair-goal-20261113/completed-512-artifacts-20261115/official-qa-sft/wikitq')
    common = load(original / 'records.jsonl', True)
    common_sources = load(original / 'source-samples.jsonl', True)
    if len(common) != len(common_sources) or len(common) != 512:
        raise ValueError('Original512 coverage differs')
    for sample, row in zip(common_sources, common):
        rebuilt = official_qa_record(sample, cfg())
        if (sample['split'] != 'train' or row['source_sample_hash'] != digest(sample)
                or row['messages'] != rebuilt['messages'] or row['target'] != rebuilt['target']):
            raise ValueError('Original official QA source/prompt/target changed')
    for a, b in zip(executed, full):
        if ((a['id'], a['source_sample_hash'], a['target']) != (b['id'], b['source_sample_hash'], b['target'])
                or a['teacher_chain_supervision'] is not False or a['training_approved'] is not True):
            raise ValueError('Matched official and executed sources or targets differ')
    # 561条补齐到576；重复的是共同前缀前15条，两臂实际曝光必须相同。
    padding = (-(len(common) + len(executed))) % 16
    retained = load(Path('configs/retained_method_20261123.json'))
    initial_adapter = retained['qa_models']['wikitq']['adapter']
    initial_hash = retained['qa_adapter_hashes']['wikitq']
    schedules = {}; configs = {}; audits = {}; encoded_by_arm = {}
    for arm, suffix in [('full_table', full), ('executed_evidence', executed)]:
        raw_rows = common + suffix + common[:padding]
        method_hash = digest({'method': 'matched-source-executed-qa-pair-v2-warm-start', 'arm': arm,
                              'initial_adapter_joint_hash': initial_hash, 'learning_rate': 1e-5,
                              'records_before_identity_rebinding': digest(raw_rows)})
        rows = []
        for i, source in enumerate(raw_rows):
            row = deepcopy(source)
            row.update(origin_training_method_hash=row['training_method_hash'], training_method_hash=method_hash,
                       qa_pair_arm=arm, qa_pair_section='common' if i < 512 else 'reviewed_source' if i < 561 else 'alignment_repeat',
                       teacher_chain_supervision=False, model_summaries=False)
            rows.append(row)
        encoded = [preflight_record(r, tokenizer) for r in rows]
        tokens = sum(sum(t != -100 for t in r['labels']) for r in encoded)
        config = {'model': '/memory/tableqa/models/Qwen2.5-3B-Instruct-aa8e7253',
                  'seed': 42, 'sampling_policy': 'frozen', 'max_seq_length': 4096,
                  'initial_adapter': initial_adapter,
                  'lora_rank': 32, 'lora_alpha': 64, 'learning_rate': 1e-5, 'answer_weight': 1,
                  'micro_batch': 1, 'gradient_accumulation_steps': 16, 'max_epochs': 1,
                  'save_total_limit': 1, 'training_method_hash': method_hash,
                  'frozen_records_sha256': digest(rows), 'frozen_supervised_tokens_per_epoch': tokens,
                  'record_actual_exposure': True}
        encoded, audit = prepare_training_data(config, rows, tokenizer)
        schedules[arm] = rows; configs[arm] = config; audits[arm] = audit; encoded_by_arm[arm] = encoded
    a, b = encoded_by_arm.values()
    # 提示长度可不同，但每一次来源和监督答案token必须相同。
    if len(a) != len(b) or any(x['source_key'] != y['source_key'] or
            [t for t in x['labels'] if t != -100] != [t for t in y['labels'] if t != -100] for x, y in zip(a, b)):
        raise ValueError('Paired source exposures or supervised token IDs differ')
    output.mkdir(parents=True)
    for arm in schedules:
        folder = output / arm; folder.mkdir()
        (folder / 'records.jsonl').write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in schedules[arm]), encoding='utf-8')
        for name, value in [('train-config.candidate.json', configs[arm]), ('encoding-audit.json', audits[arm])]:
            (folder / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    accepted_ids = {r['id'] for r in executed}
    report = {'scope': 'CPU candidate only; no weights or inference', 'common_official_records': 512,
              'reviewed_train_sources': 49, 'padding_repeated_common_records': padding,
              'records_per_arm': len(a), 'epochs': 1, 'preselected_final_step': len(a) // 16,
              'same_source_exposure_and_supervised_token_ids': True,
              'accepted_source_overlap_with_common512': len(accepted_ids & {r['id'] for r in common}),
              'distinct_sources_per_arm': len({tuple(r['source_key']) for r in a}),
              'supervised_tokens_per_arm': configs['full_table']['frozen_supervised_tokens_per_epoch'],
              'input_tokens_per_arm': {k: v['input_tokens_per_epoch'] for k, v in audits.items()},
              'input_compute_matched': False, 'chain_gate_unchanged': True, 'teacher_chain_supervision': False,
              'initialization': 'two independent copies of retained WikiTQ adapter weights; new optimizers, not checkpoint resume',
              'initial_adapter': initial_adapter, 'initial_adapter_joint_hash': initial_hash,
              'learning_rate': 1e-5, 'server_adapter_identity_and_actual_weight_change_audit_required': True,
              'new_model_calls': 0, 'training_started': False, 'outcome_counts': dict(Counter(r['decision'] for r in outcomes)),
              'evaluation_proposal': 'Two new adapters on the same original100 development R2 plans; at most334 new QA attempts, no teacher/confirmation/test; preserve original57% baseline and all14 upstream failures per arm.'}
    for name, value in [('verification.json', report), ('input-sha256.json', inputs)]:
        (output / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--tokenizer', default='runs/hitab-extension-20261117/qa-tokenizer')
    args = parser.parse_args()
    from transformers import AutoTokenizer
    prepare(args.output, AutoTokenizer.from_pretrained(args.tokenizer, local_files_only=True))
