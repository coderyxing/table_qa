"""执行后QA配对闭环：CPU预检、两组36步继续训练、审计和固定开发验证。

两组起点均为同一保留3B适配器，控制追加原表QA，候选追加已审核执行
证据QA。无新教师、合成探针、确认/test或自动采用；历史默认权重不改。
"""
import argparse
import gc
import math
from pathlib import Path
import subprocess
import sys

from tableqa.data import digest, read_jsonl, write_jsonl, table_fingerprint
from scripts.run_fixed_context_qa import load, save, sha, require
from scripts.run_accuracy_study import cfg

ARMS = ('full_table', 'executed_evidence')


def inputs(root):
    """源码及全部冻结输入逐SHA核对；阶段输出不混入输入manifest。"""
    protocol = load(root / 'protocol.json'); body = dict(protocol)
    require(body.pop('protocol_hash') == digest(body), 'Protocol differs')
    source = Path(__file__).resolve().parents[1]
    manifest = load(root / 'source/source-manifest.json')
    require(digest(manifest) == protocol['source_manifest_hash'], 'Source manifest differs')
    for name, value in manifest.items(): require(sha(source / name) == value, 'Source changed: ' + name)
    for name, value in protocol['files'].items(): require(sha(root / name) == value, 'Input changed: ' + name)
    require(protocol['arms'] == list(ARMS) and protocol['steps'] == 36 and protocol['epochs'] == 1
            and protocol['max_new_qa_attempts'] == 334, 'Registered scope differs')
    return protocol


def model_identity(protocol):
    """CPU核对底座及不可变初始适配器，不依赖GPU或信任目录名。"""
    for name, value in protocol['base_files'].items():
        require(sha(Path(protocol['qa_model']['model']) / name) == value, 'Base model changed')
    folder = Path(protocol['qa_model']['adapter'])
    require(digest({name: sha(folder / name) for name in ('adapter_config.json', 'adapter_model.safetensors')})
            == protocol['original_adapter_hash'], 'Initial adapter changed')
    adapter = load(folder / 'adapter_config.json')
    require(adapter['base_model_name_or_path'] == protocol['qa_model']['model']
            and adapter['r'] == 32 and adapter['lora_alpha'] == 64, 'Initial adapter configuration differs')


def validate_config(config, protocol):
    """禁止退回从底座重训、继承旧优化器或悄悄改变步数/学习率。"""
    require(config['model'] == protocol['qa_model']['model']
            and config.get('initial_adapter') == protocol['qa_model']['adapter']
            and not config.get('resume_from_checkpoint')
            and config['max_epochs'] == 1 and config['seed'] == 42 and config['micro_batch'] == 1
            and config['gradient_accumulation_steps'] == 16 and config['sampling_policy'] == 'frozen'
            and config['lora_rank'] == 32 and config['lora_alpha'] == 64
            and config['learning_rate'] == 1e-5, 'Warm-start training settings differ')


def qa_limit(plan):
    """旧计划已消耗的修复预算不重新发放；上游失败零新QA。"""
    if plan['status'] != 'prepared': return 0
    repairs = plan['metrics']['repairs']
    require(type(repairs) is int and repairs in (0, 1), 'Invalid original repair budget')
    return 2 - repairs


def replay_prediction(sample, plan, prediction, tokenizer, require_token_ids=True):
    """同时重建消息、输入/输出token、JSON解码、失败和分阶段计数。"""
    from tableqa.models import first_object_end
    from tableqa.accuracy_repair import answer
    from scripts.verify_representation_study import Recorded, stable_equal, trace_equal, metric_equal
    require(not prediction.get('synthetic', False), 'Synthetic predictions are not real acceptance evidence')
    require(len(prediction['generation_trace']) <= qa_limit(plan), 'Shared QA call limit differs')
    for entry in prediction['generation_trace']:
        require(entry['phase'] == 'qa', 'Unexpected new teacher/summary call')
        response = entry['response']
        if response is None: continue
        require(not response.get('synthetic', False), 'Synthetic responses are not real acceptance evidence')
        ids = tokenizer.apply_chat_template(entry['messages'], tokenize=True, add_generation_prompt=True)
        require(len(ids) == response['input_tokens'] <= 3584 and 0 < response['output_tokens'] <= 512,
                'Recorded token counts differ')
        # 原缓存没有保存输出ID：只重放消息/计数，不能补造ID冒充张量验收。
        # 两组新预测必须提供实际生成张量，不能降级到旧缓存的检查口径。
        if require_token_ids:
            require('output_token_ids' in response and 'input_token_ids' in response, 'Actual token IDs missing')
            output = response['output_token_ids']; raw = tokenizer.decode(output, skip_special_tokens=True)
            require(ids == response['input_token_ids'] and 0 < len(output) <= 512
                    and len(output) == response['output_tokens'], 'Actual token encoding differs')
        else:
            raw = response['raw_text']
        end = first_object_end(raw)
        require(raw == response['raw_text']
                and response['text'] == (raw[:end] if end is not None else raw), 'Actual output decoding differs')
    replay = Recorded(prediction['generation_trace'], tokenizer)
    actual = answer(sample, plan, replay, cfg(), 'R2'); replay.finished()
    stable_equal(actual, prediction, ['status', 'answer', 'failure', 'initial_messages',
                                     'common_preparation_hash', 'method_hash'])
    trace_equal(actual['generation_trace'], prediction['generation_trace'])
    metric_equal(actual['metrics'], prediction['metrics'])


def preflight(root):
    """服务器只用CPU重建真实来源、1152条训练编码及100缓存基线。"""
    from transformers import AutoTokenizer
    from tableqa.training import prepare_training_data
    from tableqa.accuracy_training import preflight_record
    from tableqa.accuracy_repair import official_qa_record
    from tableqa.executed_qa_training import build_records
    protocol = inputs(root); model_identity(protocol)
    for name, value in protocol['official_files'].items():
        require(sha(Path(protocol['official_root']) / name) == value, 'Official evaluator/source changed')
    require(not (root / 'server-preflight.json').exists(), 'Preserve previous server acceptance')
    tokenizer = AutoTokenizer.from_pretrained(protocol['qa_model']['model'], local_files_only=True)
    common = read_jsonl(root / 'common-records.jsonl'); sources = read_jsonl(root / 'common-sources.jsonl')
    require(len(common) == len(sources) == 512, 'Original512 source coverage differs')
    same = lambda a, b: (a['dataset'], a['id'], a['messages'], a['target'], a['source_sample_hash']) == (
        b['dataset'], b['id'], b['messages'], b['target'], b['source_sample_hash'])
    for sample, row in zip(sources, common):
        require(sample['split'] == 'train' and same(row, official_qa_record(sample, cfg())), 'Common source differs')
    train_sources = read_jsonl(root / 'review/sources.jsonl')
    train_plans = read_jsonl(root / 'review/preparations.jsonl')
    reviews = read_jsonl(root / 'review/reviews.jsonl')
    require(len(train_sources) == len(train_plans) == 100 and len(reviews) == 84, 'Review coverage differs')
    executed, outcomes = build_records(train_sources, train_plans, reviews)
    require(len(executed) == 49 and digest(executed) == protocol['reviewed_records_hash'], 'Reviewed QA export differs')
    by_id = {s['id']: s for s in train_sources}
    full = [official_qa_record(by_id[r['id']], cfg()) for r in executed]
    encodings = {}; budgets = {}
    for arm, suffix in zip(ARMS, (full, executed)):
        rows = read_jsonl(root / arm / 'records.jsonl'); config = load(root / arm / 'train-config.json')
        validate_config(config, protocol)
        expected = common + suffix + common[:15]
        require(len(rows) == len(expected) == 576 and all(same(a, b) for a, b in zip(rows, expected)),
                'Matched source schedule differs')
        require(all(r['dataset'] == 'wikitq' and r['split'] == 'train' and r['kind'] == 'answer'
                    and r['stage'] == 'qa' and r['teacher_chain_supervision'] is False
                    and r.get('model_summaries') is False for r in rows), 'Non-QA source mixed into training')
        for row in rows: preflight_record(row, tokenizer)
        encoded, budget = prepare_training_data(config, rows, tokenizer)
        require(budget == load(root / arm / 'cpu-budget.json') and len(encoded) == 576
                and budget['supervised_tokens_per_epoch'] == 5573, 'Actual training budget differs')
        require(digest([(r['input_ids'], r['labels']) for r in encoded]) == protocol['encoding_hashes'][arm],
                'Actual input/label encoding differs')
        encodings[arm] = encoded; budgets[arm] = budget
    for a, b in zip(encodings[ARMS[0]], encodings[ARMS[1]]):
        require(a['source_key'] == b['source_key'] and [t for t in a['labels'] if t != -100] ==
                [t for t in b['labels'] if t != -100], 'Matched source/target-token exposure differs')
    require(budgets[ARMS[0]]['source_exposure'] == budgets[ARMS[1]]['source_exposure'], 'Source exposures differ')
    samples = read_jsonl(root / 'evaluation/samples.jsonl'); plans = read_jsonl(root / 'evaluation/preparations.jsonl')
    baseline = read_jsonl(root / 'evaluation/baseline.jsonl')
    require(len(samples) == len(plans) == len(baseline) == 100 and sum(qa_limit(p) for p in plans) == 167,
            'Original development/shared budget differs')
    accepted = {r['id'] for r in executed}; used = sources + [s for s in train_sources if s['id'] in accepted]
    require(not {s['table_id'] for s in used} & {s['table_id'] for s in samples}, 'Train/development table ID overlap')
    require(not {table_fingerprint(s['table']) for s in used} & {table_fingerprint(s['table']) for s in samples},
            'Train/development table content overlap')
    for sample, plan, prediction in zip(samples, plans, baseline):
        require(sample['dataset'] == 'wikitq' and sample['split'] == 'validation'
                and plan['id'] == prediction['id'] == sample['id'], 'Original development identity differs')
        replay_prediction(sample, plan, prediction, tokenizer, require_token_ids=False)
    save(root / 'server-preflight.json', {'passed': True, 'protocol_hash': protocol['protocol_hash'],
         'training_records_encoded': 1152, 'reviewed_sources_rebuilt': 100, 'reviewed_qa_records': 49,
         'cached_development_replayed': 100, 'matched_source_and_target_tokens': True, 'new_model_calls': 0})


def train_one(root, arm):
    """仅在验收及本轮范围登记之后训练；已有模型目录绝不重启覆盖。"""
    from tableqa.training import train
    require(arm in ARMS, 'Unknown arm'); protocol = inputs(root); model_identity(protocol)
    acceptance = load(root / 'server-preflight.json'); approval = load(root / 'authorization.json')
    require(acceptance['passed'] is True and acceptance['protocol_hash'] == protocol['protocol_hash']
            and approval['approved'] is True and approval['protocol_hash'] == protocol['protocol_hash'], 'Scope/acceptance missing')
    require(not (root / arm / 'model').exists(), 'Never overwrite/restart an existing adapter')
    require(not subprocess.check_output(['nvidia-smi', '--query-compute-apps=pid', '--format=csv,noheader'], text=True).strip(), 'GPU occupied')
    config = load(root / arm / 'train-config.json'); validate_config(config, protocol)
    save(root / arm / 'training-summary.json', train(config, read_jsonl(root / arm / 'records.jsonl'), root / arm / 'model'))


def exposure(actual, budget):
    """逐来源核对重复曝光；不能把样本数/目标token或最终步数伪装通过。"""
    require(actual['successful_microbatches'] == 576 and actual['optimizer_steps'] == 36 and actual['epoch'] == 1,
            'Actual optimizer exposure differs')
    key = lambda row: (row['dataset'], row['id'])
    rows = actual['per_source']; expected = budget['source_exposure']
    require(sum(r['record_exposures'] for r in rows) == 576 and sum(r['target_tokens'] for r in rows) == 5573,
            'Actual total exposure differs')
    require(len(rows) == len({key(r) for r in rows}) == len(expected) == 553, 'Actual distinct source coverage differs')
    require({key(r): (r['record_exposures'], r['target_tokens']) for r in rows} ==
            {key(r): (r['record_exposures'], r['target_tokens']) for r in expected}, 'Actual per-source exposure differs')


def audit_training(root, arm):
    """初始LoRA本就非零：除有限性外必须证明权重确实发生有限的变化。"""
    import torch
    from safetensors import safe_open
    require(arm in ARMS, 'Unknown arm'); protocol = inputs(root); model_identity(protocol)
    folder = root / arm / 'model/checkpoint-36'; model = root / arm / 'model'
    require(not (root / arm / 'training-audit.json').exists(), 'Preserve previous weight audit')
    state = load(folder / 'trainer_state.json')
    require(state['global_step'] == 36 and state['epoch'] == 1, 'Training incomplete')
    exposure(load(model / 'training_actual_exposure.json'), load(root / arm / 'cpu-budget.json'))
    history = load(model / 'training_history.json'); losses = [r['loss'] for r in history if 'loss' in r]
    require(losses and all(math.isfinite(r[k]) for r in history for k in ('loss', 'grad_norm') if k in r), 'Loss/gradient history invalid')
    path = folder / 'adapter_model.safetensors'; elements = nonzero_b = changed = changed_b = 0
    square_delta = maximum_delta = 0.0
    with safe_open(path, framework='pt', device='cpu') as final, safe_open(
            Path(protocol['qa_model']['adapter']) / 'adapter_model.safetensors', framework='pt', device='cpu') as initial:
        names = list(final.keys()); require(set(names) == set(initial.keys()), 'Adapter tensor names changed')
        for name in names:
            value = final.get_tensor(name); before = initial.get_tensor(name)
            require(value.shape == before.shape and torch.isfinite(value).all().item(), 'Nonfinite or incompatible adapter weights')
            elements += value.numel(); delta = value.float() - before.float()
            require(torch.isfinite(delta).all().item(), 'Nonfinite weight change')
            different = bool(torch.count_nonzero(delta).item()); changed += different
            square_delta += delta.double().square().sum().item()
            maximum_delta = max(maximum_delta, delta.abs().max().item())
            if 'lora_B' in name:
                nonzero_b += bool(torch.count_nonzero(value).item()); changed_b += different
    require(len(names) == 504 and elements == 59867136 and nonzero_b == 252
            and changed_b > 0 and square_delta > 0 and math.isfinite(square_delta), 'Weights did not train from the initial adapter')
    adapter = load(folder / 'adapter_config.json')
    require(adapter['base_model_name_or_path'] == protocol['qa_model']['model'] and adapter['r'] == 32
            and adapter['lora_alpha'] == 64, 'Trained adapter configuration differs')
    save(root / arm / 'training-audit.json', {'passed': True, 'protocol_hash': protocol['protocol_hash'],
         'sha256': sha(path), 'adapter_identity': digest({n: sha(folder / n) for n in ('adapter_config.json', 'adapter_model.safetensors')}),
         'initial_adapter_identity': protocol['original_adapter_hash'], 'tensors': len(names), 'elements': elements,
         'nonzero_b': nonzero_b, 'changed_tensors': changed, 'changed_b': changed_b,
         'weight_change_l2': math.sqrt(square_delta), 'weight_change_max_abs': maximum_delta,
         'steps': 36, 'epoch': 1, 'first_loss': losses[0], 'last_loss': losses[-1], 'actual_sources': 553})


def infer(root):
    """两臂均只读取原100题固定计划；失败仍输出一条记录，不按答案选路。"""
    from tableqa.models import make_model
    from tableqa.accuracy_repair import answer
    from scripts.run_component_train_pilot import TokenAuditedModel
    protocol = inputs(root); model_identity(protocol)
    require(not (root / 'evaluation/results').exists(), 'Preserve existing evaluation')
    samples = read_jsonl(root / 'evaluation/samples.jsonl'); plans = read_jsonl(root / 'evaluation/preparations.jsonl')
    (root / 'evaluation/results').mkdir(); total = 0
    for arm in ARMS:
        audit = load(root / arm / 'training-audit.json'); require(audit['passed'] and audit['protocol_hash'] == protocol['protocol_hash'], 'Training audit missing')
        adapter = root / arm / 'model/checkpoint-36'
        require(digest({n: sha(adapter / n) for n in ('adapter_config.json', 'adapter_model.safetensors')}) == audit['adapter_identity'], 'Trained adapter changed')
        model = TokenAuditedModel(make_model({**protocol['qa_model'], 'adapter': str(adapter.resolve())}))
        for i, (sample, plan) in enumerate(zip(samples, plans)):
            value = answer(sample, plan, model, cfg(), 'R2'); calls = len(value['generation_trace'])
            require(calls <= qa_limit(plan), 'Shared call limit exceeded'); total += calls
            require(total <= 334, 'New QA scope exceeded')
            save(root / 'evaluation/results' / arm / f'{i:03d}.json', value)
            save(root / 'evaluation/progress.json', {'arm': arm, 'completed': i + 1, 'n': 100, 'new_qa_attempts': total})
        del model; gc.collect()
        import torch
        torch.cuda.empty_cache()


def verify(root, official):
    """逐条真实token重放和官方判分；仅报告原开发探索，绝不自动改默认。"""
    from transformers import AutoTokenizer
    from tableqa.clustered import paired_accuracy
    protocol = inputs(root)
    for name, value in protocol['official_files'].items():
        require(sha(official / name) == value, 'Official evaluator/source changed')
    for name in ('tokenizer.json', 'tokenizer_config.json', 'vocab.json', 'merges.txt'):
        require(sha(Path(protocol['qa_model']['model']) / name) == protocol['base_files'][name], 'Tokenizer changed')
    tokenizer = AutoTokenizer.from_pretrained(protocol['qa_model']['model'], local_files_only=True)
    samples = read_jsonl(root / 'evaluation/samples.jsonl'); plans = read_jsonl(root / 'evaluation/preparations.jsonl')
    predictions = {'original': read_jsonl(root / 'evaluation/baseline.jsonl')}; calls = 0
    for arm in ARMS:
        folder = root / 'evaluation/results' / arm
        require({p.name for p in folder.glob('*.json')} == {f'{i:03d}.json' for i in range(100)}, 'Prediction coverage differs')
        predictions[arm] = [load(folder / f'{i:03d}.json') for i in range(100)]
    for arm, rows in predictions.items():
        require(len(rows) == len(samples) == len(plans) == 100, 'Original source coverage differs')
        for sample, plan, prediction in zip(samples, plans, rows):
            require(sample['id'] == prediction['id'] == plan['id'], 'Prediction identity differs')
            replay_prediction(sample, plan, prediction, tokenizer, require_token_ids=arm != 'original')
            if arm != 'original': calls += len(prediction['generation_trace'])
    require(calls <= 334, 'Total generation limit exceeded')
    statistics = root / 'evaluation/statistics'; require(not statistics.exists(), 'Preserve previous statistics'); statistics.mkdir()
    scores = {}
    for arm, rows in predictions.items():
        folder = statistics / arm; folder.mkdir(); write_jsonl(folder / 'samples.jsonl', samples); write_jsonl(folder / 'predictions.jsonl', rows)
        command = [sys.executable, '-X', 'utf8', '-B', '-m', 'scripts.evaluate_wtq_official',
                   str(folder / 'samples.jsonl'), str(folder / 'predictions.jsonl'), str(folder / 'official'),
                   '--evaluator', str(official / 'evaluator.py'), '--tagged', str(official / 'tagged/data')]
        result = subprocess.run(command, cwd=Path(__file__).resolve().parents[1], text=True, encoding='utf-8', capture_output=True)
        (folder / 'official.log').write_text(result.stdout + result.stderr, encoding='utf-8')
        require(result.returncode == 0, 'Official scoring failed')
        values = load(folder / 'official/scores.json')['scores']
        require([v['id'] for v in values] == [s['id'] for s in samples], 'Official score alignment differs')
        scores[arm] = [v['score'] for v in values]
    require(sum(scores['original']) == 57, 'Retained baseline differs')
    report = {'development': {arm: paired_accuracy(samples, scores['original'], scores[arm]) for arm in ARMS},
              'candidate_vs_control': paired_accuracy(samples, scores[ARMS[0]], scores[ARMS[1]]),
              'new_qa_attempts': calls, 'new_teacher_calls': 0, 'new_prediction_records_replayed': 200,
              'cached_baseline_records_replayed': 100, 'checkpoint_selection': 'final36 only',
              'cached_baseline_replay_scope': 'messages and recorded counts; historical output token IDs unavailable',
              'same_source_exposure_and_target_tokens': True, 'input_compute_matched': False,
              'scope': 'original development exploratory comparison; no confirmation/test',
              'uncertainty': 'nominal paired-table intervals; no correction for prior development explorations or training seeds',
              'default_changed': False, 'protocol_hash': protocol['protocol_hash']}
    save(root / 'evaluation/report.json', report)
    save(root / 'evaluation/verification.json', {'passed': True, 'protocol_hash': protocol['protocol_hash'], 'report_hash': digest(report)})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=('preflight', 'train', 'audit', 'infer', 'verify'))
    parser.add_argument('--root', type=Path, required=True); parser.add_argument('--arm', choices=ARMS)
    parser.add_argument('--official', type=Path)
    args = parser.parse_args(); root = args.root.resolve()
    if args.stage == 'preflight': preflight(root)
    elif args.stage == 'train': train_one(root, args.arm)
    elif args.stage == 'audit': audit_training(root, args.arm)
    elif args.stage == 'infer': infer(root)
    else:
        require(args.official is not None, 'Pinned official evaluator required')
        verify(root, args.official.resolve())
