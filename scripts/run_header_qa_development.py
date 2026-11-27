"""已获准的一次FeTaQA双组QA对照；在8a冻结库外部署，不训练或调用教师。

freeze在模型加载前校验原库、9个基座文件、LoRA和全部预期初始消息。
run只加载一次3B，先校准历史基线，严格通过后才运行候选。verify不加载
生成模型，回读真实token ID、重建QA全过程并按表配对报告。
"""
import argparse
from collections import Counter
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time


def require(value, message):
    if not value:
        raise AssertionError(message)


def load(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def save(path, value):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + '.tmp')
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    os.replace(temp, path)


def rows(path):
    return [json.loads(x) for x in Path(path).read_text(encoding='utf-8').splitlines() if x.strip()]


def bootstrap(root, library):
    """仅为原包增加外部候选模块搜索目录，不写入冻结库。"""
    sys.path.insert(0, str(library))
    import tableqa
    require(Path(tableqa.__file__).resolve().parent.parent == library, 'Wrong execution library imported')
    tableqa.__path__.append(str(root / 'addons/tableqa'))


def cfg(proposal):
    from tableqa.inference import Settings
    return Settings(**proposal['settings'])


def binding(protocol, sample, arm):
    from tableqa.data import digest
    return digest([protocol, sample, arm])


def filename(i, sample):
    return f"{i:04d}-{hashlib.sha256(str(sample['id']).encode()).hexdigest()[:12]}.json"


def validated_inputs(root):
    from tableqa.data import digest
    p, e = load(root / 'proposal.json'), load(root / 'execution-plan.json')
    authorization = load(root / 'authorization.json')
    require(authorization['approved'] is True and authorization['execution_plan_hash'] == e['execution_plan_hash'],
            'This exact GPU scope has not been authorized')
    for name, expected in load(root / 'input-manifest.json').items():
        require(sha(root / name) == expected, 'Uploaded input changed: ' + name)
    for item, key in [(p, 'method_hash'), (e, 'execution_plan_hash')]:
        unhashed = dict(item); expected = unhashed.pop(key)
        require(digest(unhashed) == expected, 'Proposal identity mismatch')
    samples, preps, baseline = (rows(root / name) for name in ['samples.jsonl', 'preparations.jsonl', 'historical-baseline.jsonl'])
    require(len(samples) == len(preps) == len(baseline) == 100, 'Exact 100-question coverage required')
    require(digest(samples) == p['samples_hash'] and digest(preps) == p['preparations_hash'] and
            digest(baseline) == p['baseline_hash'], 'Historical source binding changed')
    for s, prep, b in zip(samples, preps, baseline):
        require(s['split'] == 'validation' and s['dataset'] == 'fetaqa' and s['id'] == prep['id'] == b['id'] and
                b['common_preparation_hash'] == digest(prep), 'Source/preparation identity differs')
    return p, e, samples, preps, baseline


def model_identity(root, proposal):
    """全文读取实际文件，路径相同不能代替权重相同。"""
    from tableqa.data import digest
    base = Path(proposal['qa_model']['model']); adapter = Path(proposal['qa_model']['adapter'])
    meta = load(root / 'official-model-metadata.json')
    require(meta['sha'] == 'aa8e72537993ba99e69dfaafa59ed015b17504d1', 'Wrong official model revision')
    indexed = {e['rfilename']: e for e in meta['siblings']}
    names = ['config.json', 'generation_config.json', 'model.safetensors.index.json',
             'tokenizer.json', 'tokenizer_config.json', 'vocab.json', 'merges.txt',
             'model-00001-of-00002.safetensors', 'model-00002-of-00002.safetensors']
    result = {}
    for name in names:
        path, entry = base / name, indexed[name]
        require(path.stat().st_size == entry['size'], 'Base runtime size mismatch: ' + name)
        actual = sha(path)
        if entry.get('lfs'):
            require(actual == entry['lfs']['sha256'], 'Base weight SHA mismatch: ' + name)
        else:
            raw = path.read_bytes()
            require(hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest() == entry['blobId'],
                    'Base file Git blob mismatch: ' + name)
        result[name] = actual
    weights = {name: sha(adapter / name) for name in ['adapter_config.json', 'adapter_model.safetensors']}
    require(digest(weights) == proposal['qa_adapter_hash'], 'Selected LoRA identity changed')
    return {'base_files': result, 'adapter_files': weights, 'adapter_identity': digest(weights)}


def freeze(root):
    from tableqa.data import digest
    from tableqa.accuracy_repair import qa_messages
    from tableqa.header_qa_candidate import message_builder
    from tableqa.inference import public
    from tableqa.representation import restored_rows
    from scripts.run_accuracy_study import source_hash
    from transformers import AutoTokenizer
    p, e, samples, preps, baseline = validated_inputs(root)
    require(source_hash() == p['frozen_execution_library_hash'], 'Frozen 8a library changed')
    for name, expected in p['code_hashes'].items():
        relative = 'addons/' + name if name.startswith('tableqa/') else 'cpu-provenance/' + name
        require(sha(root / relative) == expected, 'CPU candidate source changed: ' + name)
    identity = model_identity(root, p)
    tokenizer = AutoTokenizer.from_pretrained(p['qa_model']['model'], local_files_only=True)
    expected = {'baseline': {r['id']: r['messages'] for r in rows(root / 'expected-baseline-messages.jsonl')},
                'candidate': {r['id']: r['messages'] for r in rows(root / 'expected-messages.jsonl')}}
    audit = {r['id']: r for r in rows(root / 'cpu-applicability.jsonl')}
    count = 0
    for s, prep in zip(samples, preps):
        if prep['status'] != 'prepared':
            continue
        visible = restored_rows(s, prep)
        for arm, messages in [('baseline', qa_messages(public(s), visible, 'table')),
                              ('candidate', message_builder(public(s), visible, 'table'))]:
            require(messages == expected[arm][s['id']], 'Server reconstructed a different prompt')
            n = len(tokenizer.apply_chat_template(messages, tokenize=True, add_generation_prompt=True))
            key = 'original_input_tokens' if arm == 'baseline' else 'candidate_input_tokens'
            require(n == audit[s['id']][key] <= 3584, 'Server tokenizer differs from CPU preflight')
        count += 1
    require(count == 91, 'Unexpected prepared count')
    from importlib.metadata import version
    packages = {n: version(n) for n in ['sacrebleu', 'rouge-score', 'transformers', 'torch', 'peft']}
    require(packages['sacrebleu'] == '2.4.3' and packages['rouge-score'] == '0.1.2', 'Metric packages changed')
    protocol = {'proposal_hash': p['method_hash'], 'execution_plan_hash': e['execution_plan_hash'],
                'library_hash': source_hash(), 'model_identity': identity, 'packages': packages,
                'input_manifest_hash': digest(load(root / 'input-manifest.json')), 'runner_sha256': sha(__file__),
                'prepared': count, 'expected_qa_messages': 182, 'new_training': False, 'new_teacher_calls': 0}
    protocol['runtime_method_hash'] = digest(protocol)
    if (root / 'runtime-protocol.json').exists():
        require(load(root / 'runtime-protocol.json') == protocol, 'Preserve original runtime protocol')
    else:
        save(root / 'runtime-protocol.json', protocol)
    save(root / 'queue-status.json', {'phase': 'cpu_frozen_ready', 'timestamp': time.time()})
    print('CPU frozen: model identity and 182 initial messages verified', flush=True)


class TokenAuditedModel:
    """不改变生成参数或张量，只额外留存真实模型输入/输出token ID。"""
    def __init__(self, backend):
        self.backend, self.captured = backend, None
        original = backend.model.generate
        def capture(*args, **kwargs):
            generated = original(*args, **kwargs)
            prompt = kwargs['input_ids']; n = prompt.shape[-1]
            self.captured = {'input_token_ids': prompt[0].detach().cpu().tolist(),
                             'output_token_ids': generated[0, n:].detach().cpu().tolist()}
            return generated
        backend.model.generate = capture
    def generate(self, messages):
        self.captured = None
        response = self.backend.generate(messages)
        require(self.captured is not None, 'Backend did not expose token audit')
        require(len(self.captured['input_token_ids']) == response['input_tokens'] and
                len(self.captured['output_token_ids']) == response['output_tokens'], 'Backend token accounting differs')
        return {**response, **self.captured}


class FirstMessageGuard:
    def __init__(self, backend, expected, maximum_calls):
        self.backend, self.expected, self.maximum, self.calls = backend, expected, maximum_calls, 0
    def generate(self, messages):
        require(self.calls < self.maximum, 'Exceeded per-question QA call limit')
        if self.calls == 0:
            require(messages == self.expected, 'First GPU prompt differs from frozen CPU prompt')
        self.calls += 1
        return self.backend.generate(messages)


def anchor(predictions, historical):
    """新基线必须复现答案和实际输入token；否则候选不执行。"""
    for new, old in zip(predictions, historical):
        for key in ['id', 'status', 'answer', 'failure', 'initial_messages', 'common_preparation_hash']:
            require(new.get(key) == old.get(key), 'Fresh baseline anchor mismatch: ' + old['id'] + '/' + key)
        require(len(new['generation_trace']) == len(old['generation_trace']), 'Fresh baseline call count drift')
        for a, b in zip(new['generation_trace'], old['generation_trace']):
            require(a['messages'] == b['messages'], 'Fresh baseline repair prompt drift')
            require(a['response']['input_tokens'] == b['response']['input_tokens'], 'Fresh baseline input token drift')


def run(root):
    import fcntl
    from tableqa.data import digest
    from tableqa.accuracy_repair import answer as baseline_answer
    from tableqa.header_qa_candidate import answer as candidate_answer
    from tableqa.models import make_model
    from scripts.run_accuracy_study import source_hash
    p, e, samples, preps, historical = validated_inputs(root)
    protocol = load(root / 'runtime-protocol.json')
    require(protocol['runner_sha256'] == sha(__file__) and source_hash() == protocol['library_hash'], 'Frozen runtime changed')
    lock = (root / 'run.lock').open('a')
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    require(model_identity(root, p) == protocol['model_identity'], 'Weights changed before GPU load')
    gpu = subprocess.check_output(['nvidia-smi', '--id=0', '--query-gpu=uuid,memory.used', '--format=csv,noheader,nounits'], text=True).strip()
    gpu_uuid, used = [x.strip() for x in gpu.split(',')]
    apps = subprocess.check_output(['nvidia-smi', '--query-compute-apps=gpu_uuid,pid', '--format=csv,noheader'], text=True)
    require(int(used) < 128 and gpu_uuid not in apps, 'GPU0 is busy; no unrelated process will be stopped')
    save(root / 'gpu-start-observation.json', {'gpu': gpu, 'compute_apps': apps, 'timestamp': time.time()})
    backend = TokenAuditedModel(make_model(p['qa_model']))
    if not (root / 'warmup.json').exists():
        save(root / 'warmup.json', backend.generate([{'role': 'system', 'content': 'Return JSON.'},
                                                   {'role': 'user', 'content': 'Return {"ready":true}.'}]))
    expected = {'baseline': {r['id']: r['messages'] for r in rows(root / 'expected-baseline-messages.jsonl')},
                'candidate': {r['id']: r['messages'] for r in rows(root / 'expected-messages.jsonl')}}
    for arm in ['baseline', 'candidate']:
        save(root / 'queue-status.json', {'phase': 'running_' + arm, 'timestamp': time.time()})
        predictions = []
        for i, (s, prep) in enumerate(zip(samples, preps)):
            path = root / arm / filename(i, s); bound = binding(protocol, s, arm)
            if path.exists():
                saved = load(path); require(saved['binding'] == bound, 'Resume binding changed'); pred = saved['prediction']
            else:
                maximum = 0 if prep['status'] != 'prepared' else 1 + p['settings']['max_repairs'] - prep['metrics']['repairs']
                guard = FirstMessageGuard(backend, expected[arm].get(s['id']), maximum)
                pred = (baseline_answer(s, prep, guard, cfg(p), 'R2') if arm == 'baseline' else
                        candidate_answer(s, prep, guard, cfg(p), protocol['runtime_method_hash']))
                save(path, {'binding': bound, 'prediction': pred})
            predictions.append(pred)
            save(root / 'progress.json', {'arm': arm, 'index': i + 1, 'n': 100, 'timestamp': time.time()})
            print(f'{arm} QA {i+1}/100', flush=True)
        (root / (arm + '-predictions.jsonl')).write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in predictions), encoding='utf-8')
        if arm == 'baseline':
            anchor(predictions, historical)
            save(root / 'baseline-anchor.json', {'passed': True, 'n': 100, 'predictions_hash': digest(predictions)})
    save(root / 'queue-status.json', {'phase': 'gpu_complete_awaiting_cpu_verification', 'timestamp': time.time()})


def verify(root):
    from tableqa.data import digest
    from tableqa.accuracy_repair import answer as baseline_answer
    from tableqa.header_qa_candidate import answer as candidate_answer
    from tableqa.reporting import freeform_metrics
    from tableqa.clustered import paired_freeform
    from scripts.run_accuracy_study import source_hash
    from scripts.verify_representation_study import Recorded, stable_equal, trace_equal, metric_equal
    from transformers import AutoTokenizer
    p, e, samples, preps, historical = validated_inputs(root)
    protocol = load(root / 'runtime-protocol.json')
    require(sha(__file__) == protocol['runner_sha256'] and source_hash() == protocol['library_hash'], 'Frozen runtime changed')
    require(model_identity(root, p) == protocol['model_identity'], 'Weights changed after GPU run')
    tokenizer = AutoTokenizer.from_pretrained(p['qa_model']['model'], local_files_only=True)
    all_predictions, costs = {}, {}
    for arm in ['baseline', 'candidate']:
        predictions = rows(root / (arm + '-predictions.jsonl'))
        require(len(predictions) == 100, 'Incomplete prediction denominator')
        for i, (s, prep, pred) in enumerate(zip(samples, preps, predictions)):
            record = load(root / arm / filename(i, s))
            require(record['binding'] == binding(protocol, s, arm) and record['prediction'] == pred, 'Aggregate/case binding differs')
            for t in pred['generation_trace']:
                response = t.get('response')
                if response is not None:
                    require(tokenizer.apply_chat_template(t['messages'], tokenize=True, add_generation_prompt=True) == response['input_token_ids'],
                            'Input token IDs differ from actual generation')
                    require(len(response['output_token_ids']) == response['output_tokens'] and
                            tokenizer.decode(response['output_token_ids'], skip_special_tokens=True) == response['raw_text'],
                            'Output token IDs/raw decoded text differ')
            replay = Recorded(pred['generation_trace'], tokenizer, pred.get('failure'))
            rebuilt = (baseline_answer(s, prep, replay, cfg(p), 'R2') if arm == 'baseline' else
                       candidate_answer(s, prep, replay, cfg(p), protocol['runtime_method_hash']))
            replay.finished()
            stable_equal(rebuilt, pred, ['id', 'status', 'failure', 'answer', 'initial_messages', 'common_preparation_hash', 'method_hash'])
            trace_equal(rebuilt['generation_trace'], pred['generation_trace']); metric_equal(rebuilt['metrics'], pred['metrics'])
        all_predictions[arm] = predictions
        costs[arm] = {k: sum(r['metrics']['qa'][k] for r in predictions) for k in
                      ['model_calls', 'repairs', 'input_tokens', 'output_tokens', 'model_seconds', 'total_seconds']}
    anchor(all_predictions['baseline'], historical)
    metrics = {name: freeform_metrics(preds, samples) for name, preds in all_predictions.items()}
    require(abs(metrics['baseline']['sacrebleu'] - p['baseline_metrics']['sacrebleu']) < 1e-9, 'Fresh baseline metric differs')
    audit = {r['id']: r for r in rows(root / 'cpu-applicability.jsonl')}
    controls = [(a, b) for a, b in zip(all_predictions['baseline'], all_predictions['candidate'])
                if not audit[a['id']].get('messages_changed', False)]
    drift = [a['id'] for a, b in controls if a['answer'] != b['answer'] or a['status'] != b['status']]
    save(root / 'verification-progress.json', {'qa_records_replayed': 200, 'bootstrap_started': True, 'timestamp': time.time()})
    paired = paired_freeform(samples, all_predictions['baseline'], all_predictions['candidate'], repeats=10000, seed=2086)
    report = {'phase': 'original_development', 'n': 100, 'verified_qa_records': 200,
              'shared_plans_hash': p['preparations_hash'], 'method_hash': protocol['runtime_method_hash'],
              'metrics': metrics, 'paired': paired, 'unchanged_input_answer_drift_ids': drift,
              'costs_new_qa_only': costs, 'warmup': load(root / 'warmup.json'),
              'cost_scope': 'QA backend elapsed includes tokenization/audit transfer; teacher reused; not new online end-to-end latency',
              'new_training': False, 'new_teacher_calls': 0, 'confirmation_or_test': False,
              'human_factual_consistency': None, 'no_automatic_promotion_or_followup': True}
    save(root / 'report.json', report)
    save(root / 'verification.json', {'passed': True, 'report_hash': digest(report), 'runner_sha256': sha(__file__),
                                       'source_hash': source_hash(), 'qa_records': 200})
    save(root / 'queue-status.json', {'phase': 'development_verified', 'timestamp': time.time()})
    print('development_verified', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument('--library', type=Path, default=Path('/memory/tableqa/runs/accuracy-repair-goal-20261113/source'))
    parser.add_argument('--stage', choices=['freeze', 'run', 'verify'], required=True)
    args = parser.parse_args(); root, library = args.root.resolve(), args.library.resolve()
    bootstrap(root, library)
    try:
        {'freeze': freeze, 'run': run, 'verify': verify}[args.stage](root)
    except Exception as exc:
        save(root / 'queue-status.json', {'phase': 'failed_' + args.stage, 'error': type(exc).__name__ + ': ' + str(exc), 'timestamp': time.time()})
        raise


if __name__ == '__main__':
    main()
