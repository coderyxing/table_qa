"""原Wiki训练百题的计划语义复核试跑：最多79次复核+84次QA，不训练。

复用已验证的原R2准备及基线；所有源题保留，复核失败可回滚原有效
计划但仍消耗共享名额。弱答案匹配不自动批准新链或扩大采集。
"""
import argparse
from pathlib import Path
import subprocess
import sys

from tableqa.data import digest, read_jsonl, write_jsonl
from tableqa.semantic_plan_revision import METHOD, route, revise, answer, method_spec
from scripts.run_accuracy_study import cfg
from scripts.run_fixed_context_qa import load, save, sha, require


def inputs(root):
    """先校验冻结协议、源码和原始输入，阶段输出不得覆盖输入。"""
    protocol = load(root / 'protocol.json'); body = dict(protocol)
    require(body.pop('protocol_hash') == digest(body), 'Protocol changed')
    manifest = load(root / 'source/source-manifest.json'); source = Path(__file__).resolve().parents[1]
    require(digest(manifest) == protocol['source_manifest_hash'], 'Source manifest changed')
    for name, value in manifest.items(): require(sha(source / name) == value, 'Source changed: ' + name)
    for name, value in protocol['files'].items(): require(sha(root / name) == value, 'Input changed: ' + name)
    require(protocol['method'] == METHOD and protocol['dataset'] == 'wikitq'
            and protocol['max_new_revision_calls'] == 79 and protocol['max_new_qa_calls'] == 84
            and protocol['max_new_generations'] == 163 and protocol['full_pipeline_call_cap'] == 284,
            'Registered scope changed')
    require(protocol['method_hash'] == digest(method_spec(cfg())), 'Revision behavior changed')
    return protocol


def identity(protocol, kind):
    """按本轮所用模型核对全部权重文件；QA另核对原适配器联合hash。"""
    for name, value in protocol['model_files'][kind].items():
        require(sha(Path(protocol['models'][kind]['model']) / name) == value, 'Model file changed: ' + name)
    if kind == 'qa':
        folder = Path(protocol['models']['qa']['adapter'])
        require(digest({n: sha(folder / n) for n in ('adapter_config.json', 'adapter_model.safetensors')})
                == protocol['qa_adapter_hash'], 'Retained QA adapter changed')


def tokens(entry, tokenizer):
    """真实结果必须保存实际生成张量，不允许合成fixture混入验收。"""
    from tableqa.models import first_object_end
    response = entry['response']
    require(not entry.get('synthetic', False), 'Synthetic entry is not real evidence')
    if response is None: return
    require(not response.get('synthetic', False), 'Synthetic response is not real evidence')
    ids = tokenizer.apply_chat_template(entry['messages'], tokenize=True, add_generation_prompt=True)
    require('input_token_ids' in response and 'output_token_ids' in response, 'Actual token IDs missing')
    output = response['output_token_ids']; raw = tokenizer.decode(output, skip_special_tokens=True)
    end = first_object_end(raw)
    require(ids == response['input_token_ids'] and len(ids) == response['input_tokens'] <= 3584
            and len(output) == response['output_tokens'] and 0 < len(output) <= 512, 'Actual token/count mismatch')
    require(raw == response['raw_text'] and response['text'] == (raw[:end] if end is not None else raw), 'Output decoding mismatch')


def preflight(root):
    """仅CPU核对原百题、模型身份、全部复核消息与逐题调用上限。"""
    from transformers import AutoTokenizer
    protocol = inputs(root)
    require(not (root / 'server-preflight.json').exists(), 'Preserve previous acceptance')
    identity(protocol, 'teacher'); identity(protocol, 'qa')
    for name, value in protocol['official_files'].items():
        require(sha(Path(protocol['official_root']) / name) == value, 'Official scoring source changed')
    tokenizer = AutoTokenizer.from_pretrained(protocol['models']['teacher']['model'], local_files_only=True)
    samples = read_jsonl(root / 'samples.jsonl'); parents = read_jsonl(root / 'parents.jsonl')
    baseline = read_jsonl(root / 'baseline.jsonl'); expected = read_jsonl(root / 'cpu-routes.jsonl')
    require(len(samples) == len(parents) == len(baseline) == len(expected) == 100
            and len({s['id'] for s in samples}) == 100, 'Original100 source coverage differs')
    for sample, parent, old, wanted in zip(samples, parents, baseline, expected):
        require(sample['dataset'] == 'wikitq' and sample['split'] == 'train'
                and sample['id'] == parent['id'] == old['id'] == wanted['id'], 'Only original train sources allowed')
        require(old['common_preparation_hash'] == digest(parent), 'Baseline is not bound to original preparation')
        actual = route(sample, parent, cfg(), tokenizer)
        require(actual['decision'] == wanted['decision'] and actual['input_tokens'] == wanted['input_tokens']
                and actual['parent_preparation_hash'] == wanted['parent_preparation_hash'], 'CPU routing differs')
        require(digest(actual['messages']) == wanted['messages_hash'], 'Actual revision input differs')
        require(wanted['total_pipeline_call_cap'] <= 3, 'Shared call cap differs')
    save(root / 'server-preflight.json', {'passed': True, 'protocol_hash': protocol['protocol_hash'],
         'original_sources': 100, 'new_revision_call_cap': 79, 'new_qa_call_cap': 84,
         'new_model_calls': 0, 'reference_based_routing': False})


def bootstrap(root, kind):
    """GPU阶段要求完整CPU验收、范围登记和空闲GPU，不重启已有结果。"""
    protocol = inputs(root)
    for name, field in [('server-preflight.json', 'passed'), ('authorization.json', 'approved')]:
        result = load(root / name)
        require(result[field] is True and result['protocol_hash'] == protocol['protocol_hash'], 'Acceptance/scope missing')
    require(not subprocess.check_output(['nvidia-smi', '--query-compute-apps=pid', '--format=csv,noheader'], text=True).strip(), 'GPU occupied')
    identity(protocol, kind)
    return protocol


def run_revision(root):
    """只调用复核模型；各题的原准备来自输入，不重新生成首轮计划。"""
    from tableqa.models import make_model
    from scripts.run_component_train_pilot import TokenAuditedModel
    require(not (root / 'revisions').exists(), 'Never restart existing revision results')
    protocol = bootstrap(root, 'teacher'); model = TokenAuditedModel(make_model(protocol['models']['teacher']))
    samples = read_jsonl(root / 'samples.jsonl'); parents = read_jsonl(root / 'parents.jsonl'); total = 0
    for i, (sample, parent) in enumerate(zip(samples, parents)):
        prepared = revise(sample, parent, model, cfg(), model.tokenizer)
        total += prepared['plan_revision']['review_attempts']; require(total <= 79, 'Revision call cap exceeded')
        save(root / 'revisions' / f'{i:03d}.json', prepared)
        save(root / 'progress.json', {'stage': 'revision', 'completed': i + 1, 'n': 100, 'new_revision_calls': total})


def run_qa(root):
    """原3B回答；复核消耗的名额不恢复，所有原失败仍输出失败记录。"""
    from tableqa.models import make_model
    from scripts.run_component_train_pilot import TokenAuditedModel
    require(not (root / 'predictions').exists(), 'Never restart existing QA results')
    protocol = bootstrap(root, 'qa'); model = TokenAuditedModel(make_model(protocol['models']['qa']))
    samples = read_jsonl(root / 'samples.jsonl')
    require({p.name for p in (root / 'revisions').glob('*.json')} == {f'{i:03d}.json' for i in range(100)}, 'Revision coverage differs')
    total = 0
    for i, sample in enumerate(samples):
        prepared = load(root / 'revisions' / f'{i:03d}.json')
        result = answer(sample, prepared, model, cfg()); total += len(result['generation_trace'])
        require(total <= 84 and prepared['metrics']['model_calls'] + len(result['generation_trace']) <= 3, 'Shared QA cap exceeded')
        save(root / 'predictions' / f'{i:03d}.json', result)
        save(root / 'progress.json', {'stage': 'qa', 'completed': i + 1, 'n': 100, 'new_qa_calls': total})


def verify(root, official):
    """新复核及QA全量真实token重放；官方弱筛不等同语义批准。"""
    from transformers import AutoTokenizer
    from tableqa.accuracy_training import review_identity, pilot_gate
    from tableqa.clustered import paired_accuracy
    from scripts.verify_representation_study import Recorded, stable_equal, trace_equal, metric_equal
    protocol = inputs(root)
    for name, value in protocol['official_files'].items(): require(sha(official / name) == value, 'Official source changed')
    tokenizers = {}
    for kind in ('teacher', 'qa'):
        for name in ('tokenizer.json', 'tokenizer_config.json', 'vocab.json', 'merges.txt'):
            require(sha(Path(protocol['models'][kind]['model']) / name) == protocol['model_files'][kind][name], 'Tokenizer changed')
        tokenizers[kind] = AutoTokenizer.from_pretrained(protocol['models'][kind]['model'], local_files_only=True)
    samples = read_jsonl(root / 'samples.jsonl'); parents = read_jsonl(root / 'parents.jsonl')
    old = read_jsonl(root / 'baseline.jsonl'); candidate = []; reviews = []; calls = qa_calls = 0
    for folder in ('revisions', 'predictions'):
        require({p.name for p in (root / folder).glob('*.json')} == {f'{i:03d}.json' for i in range(100)}, 'Exact new result coverage required')
    for i, (sample, parent) in enumerate(zip(samples, parents)):
        prepared = load(root / 'revisions' / f'{i:03d}.json'); q = load(root / 'predictions' / f'{i:03d}.json')
        require(not prepared.get('synthetic', False) and not q.get('synthetic', False), 'Reject synthetic results')
        prefix = len(parent['generation_trace'])
        require(prepared['generation_trace'][:prefix] == parent['generation_trace'], 'Original plan history changed')
        revision = prepared['generation_trace'][prefix:]
        require(len(revision) == prepared['plan_revision']['review_attempts'] <= 1, 'Revision attempt count differs')
        for entry in revision: tokens(entry, tokenizers['teacher'])
        replay = Recorded(revision, tokenizers['teacher'])
        rebuilt = revise(sample, parent, replay, cfg(), tokenizers['teacher']); replay.finished()
        stable_equal(rebuilt, prepared, ['id', 'dataset', 'status', 'operations', 'operation_chain', 'trace', 'evidence',
                                         'failure', 'revision_protocol', 'semantic_verification'])
        stable_equal(rebuilt['plan_revision'], prepared['plan_revision'], ['decision', 'parent_preparation_hash',
                     'public_source_hash', 'method_hash', 'input_tokens', 'review_attempts', 'failure', 'qa_view_changed'])
        trace_equal(rebuilt['generation_trace'], prepared['generation_trace']); metric_equal(rebuilt['metrics'], prepared['metrics'])
        for entry in q['generation_trace']: tokens(entry, tokenizers['qa'])
        replay = Recorded(q['generation_trace'], tokenizers['qa'])
        actual = answer(sample, prepared, replay, cfg()); replay.finished()
        stable_equal(actual, q, ['status', 'answer', 'failure', 'failure_stage', 'initial_messages', 'method_hash', 'common_preparation_hash'])
        trace_equal(actual['generation_trace'], q['generation_trace']); metric_equal(actual['metrics'], q['metrics'])
        require(prepared['metrics']['model_calls'] + len(q['generation_trace']) <= 3, 'Per-question call cap exceeded')
        calls += len(revision); qa_calls += len(q['generation_trace']); candidate.append(q)
        reviews.append({**review_identity(sample, prepared, q), 'decision': None, 'conditions_checked': None,
                        'reviewer_type': None, 'reviewer_id': None, 'notes': ''})
    require(calls <= 79 and qa_calls <= 84 and calls + qa_calls <= 163, 'New generation scope exceeded')
    output = root / 'statistics'; require(not output.exists(), 'Preserve prior statistics'); output.mkdir()
    scored = {}
    for name, rows in [('baseline', old), ('candidate', candidate)]:
        folder = output / name; folder.mkdir(); write_jsonl(folder / 'samples.jsonl', samples); write_jsonl(folder / 'predictions.jsonl', rows)
        command = [sys.executable, '-X', 'utf8', '-B', '-m', 'scripts.evaluate_wtq_official', str(folder / 'samples.jsonl'),
                   str(folder / 'predictions.jsonl'), str(folder / 'official'), '--evaluator', str(official / 'evaluator.py'),
                   '--tagged', str(official / 'tagged/data')]
        result = subprocess.run(command, cwd=Path(__file__).resolve().parents[1], text=True, encoding='utf-8', capture_output=True)
        (folder / 'official.log').write_text(result.stdout + result.stderr, encoding='utf-8'); require(result.returncode == 0, 'Official scoring failed')
        values = load(folder / 'official/scores.json')['scores']; require([r['id'] for r in values] == [s['id'] for s in samples], 'Official score order differs')
        scored[name] = [r['score'] for r in values]
    require(sum(scored['baseline']) == 51, 'Original training weak score differs')
    weak = sum(scored['candidate'])
    report = {'scope': 'same original Wiki100 training sources; not independent evaluation or development improvement',
              'paired_weak_answer_score': paired_accuracy(samples, scored['baseline'], scored['candidate']),
              'new_revision_calls': calls, 'new_qa_calls': qa_calls, 'new_generations': calls + qa_calls,
              'new_initial_plan_calls': 0, 'training_started': False, 'default_changed': False,
              'semantic_reviews_pending': weak, 'candidate_gate': pilot_gate(100, 0, True, pending_review=weak),
              'old_teacher_gate_unchanged': True, 'protocol_hash': protocol['protocol_hash']}
    write_jsonl(root / 'semantic-review-template.jsonl', reviews)
    save(root / 'report.json', report); save(root / 'verification.json', {'passed': True, 'protocol_hash': protocol['protocol_hash'], 'report_hash': digest(report)})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=('preflight', 'revision', 'qa', 'verify'))
    parser.add_argument('--root', type=Path, required=True); parser.add_argument('--official', type=Path)
    args = parser.parse_args(); root = args.root.resolve()
    if args.stage == 'preflight': preflight(root)
    elif args.stage == 'revision': run_revision(root)
    elif args.stage == 'qa': run_qa(root)
    else:
        require(args.official is not None, 'Pinned evaluator required'); verify(root, args.official.resolve())
