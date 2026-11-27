"""原开发固定计划执行范围对照；freeze/smoke仅CPU，run须绑定新的用户授权。

新结果保存在独立目录，既不覆盖旧分数，也不自动修改默认方案。
"""
import argparse
from copy import deepcopy
import gc
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

from tableqa.data import digest, read_jsonl, write_jsonl
from tableqa.execution_receipt import answer, qa_messages, method_spec
from scripts.run_accuracy_study import cfg
from scripts.run_component_train_pilot import TokenAuditedModel
from scripts.run_fixed_context_qa import load, save, sha, require
from scripts.verify_representation_study import Recorded, stable_equal, trace_equal, metric_equal


DATASETS = ('wikitq', 'tabfact')


def freeze(workspace, root):
    """冻结原200题、旧计划/回答、真实提示和实际依赖源码，不选择成功子集。"""
    from transformers import AutoTokenizer
    require(not root.exists(), 'Preserve previous receipt freeze')
    base = workspace/'runs/teacher-contract-v3b-20261116/final-verified'
    audit_root = workspace/'runs/input-execution-audit-20261123'
    # 审计输入若已改变，先停止，不能用旧通过标志为新输入背书。
    for relative, expected in load(audit_root/'input-manifest.json').items():
        require(sha(workspace/relative) == expected, 'Audited input changed: '+relative)
    cache = workspace/'runs/hitab-extension-20261117/qa-tokenizer'
    for name, entry in load(cache/'verification.json')['files'].items():
        require(sha(cache/name) == entry['sha256'], 'Tokenizer cache changed')
    tokenizer = AutoTokenizer.from_pretrained(str(cache), local_files_only=True, trust_remote_code=False)
    count = lambda m: len(tokenizer.apply_chat_template(m, tokenize=True, add_generation_prompt=True))
    all_cases, groups = [], {}
    for ds in DATASETS:
        samples = read_jsonl(base/ds/'samples.jsonl')
        old = read_jsonl(base/ds/'baseline/predictions.jsonl')
        protocol = load(base/ds/'protocol.json')
        require(len(samples) == len(old) == 100 and digest(samples) == protocol['samples_hash']
                and digest(old) == protocol['baseline_predictions_hash'], 'Original cohort changed')
        plan_root = workspace/'runs/accuracy-repair-goal-20261113/completed-512-artifacts-20261115/development'/ds/'R2/plan'
        plans = {v['preparation']['id']: v for p in plan_root.glob('*.json') for v in [load(p)]}
        maximum = prepared = 0
        for index, (sample, baseline) in enumerate(zip(samples, old)):
            prep = plans[sample['id']]['preparation']
            require(plans[sample['id']]['sample_hash'] == digest(sample)
                    and baseline['common_preparation_hash'] == digest(prep)
                    and baseline['id'] == sample['id'], 'Original plan binding differs')
            case = {'dataset': ds, 'index': index, 'sample': sample, 'preparation': prep,
                    'baseline': baseline, 'expected_messages': None, 'max_new_calls': 0}
            if prep['status'] == 'prepared':
                messages, _, _ = qa_messages(sample, prep, 'template')
                require(messages[0] == baseline['initial_messages'][0], 'QA system differs')
                payload = json.loads(messages[1]['content']);payload.pop('execution_receipt', None)
                require(payload == json.loads(baseline['initial_messages'][1]['content']), 'Primary evidence differs')
                used = prep['metrics']['repairs']
                require(type(used) is int and used in (0, 1), 'Invalid upstream repair budget')
                length = count(messages)
                require(length <= 3584, 'Candidate initial input exceeds budget')
                case.update(expected_messages=messages, input_tokens=length, max_new_calls=2-used)
                maximum += case['max_new_calls'];prepared += 1
            all_cases.append(case)
        groups[ds] = {'qa_model': protocol['qa_model'], 'adapter_hash': protocol['qa_adapter_hash'],
                      'n': 100, 'prepared': prepared, 'original_failures': 100-prepared,
                      'max_new_calls': maximum}
    base_identity = load(workspace/'runs/scope-qa-execution-20261123/final-verified/model-identity.json')['base']
    require(len(base_identity) == 9, 'Expected the verified original 3B runtime identity')
    # 复制完整Python依赖，运行时从该目录启动；不修改运行过的8a库。
    root.mkdir(parents=True)
    source = root/'source'; files = {}
    for folder in ('tableqa', 'scripts'):
        for path in sorted((workspace/folder).rglob('*.py')):
            relative = path.relative_to(workspace)
            target = source/relative;target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target);files[relative.as_posix()] = sha(target)
    save(source/'source-manifest.json', files)
    save(root/'cases.json', all_cases)
    proposal = {'method': method_spec(), 'scope': 'original WikiTQ/TabFact development fixed plans only',
                'groups': groups, 'cases_hash': digest(all_cases), 'source_manifest_hash': digest(files),
                'base_identity': base_identity, 'max_new_calls': sum(g['max_new_calls'] for g in groups.values()),
                'new_teacher_calls': 0, 'training': False, 'confirmation': False, 'test': False,
                'fetaqa': False, 'warmup_calls': 0, 'input_budget': 3584, 'generation_budget': 512,
                'selection': 'all original 100 per dataset; failures retained; no answer-based routing',
                'interpretation': 'exploratory fixed-plan QA contrast; not new independent confirmation',
                'stop_rule': 'no primary-metric improvement: reject for that dataset; no same-cohort prompt stacking',
                'adoption': 'no automatic adoption, training or new confirmation; old independent results stay unchanged'}
    proposal['proposal_hash'] = digest(proposal)
    save(root/'proposal.json', proposal)
    print(json.dumps({k: proposal[k] for k in ('groups', 'max_new_calls', 'proposal_hash')}, ensure_ascii=False))


def inputs(root):
    """每次执行和验收前核对冻结源码、来源及预期首轮消息。"""
    proposal, cases = load(root/'proposal.json'), load(root/'cases.json')
    body = dict(proposal);expected = body.pop('proposal_hash')
    require(digest(body) == expected and digest(cases) == proposal['cases_hash'], 'Frozen proposal/cases changed')
    require(proposal['method'] == method_spec(), 'Receipt method changed')
    source = Path(__file__).resolve().parents[1]
    manifest = load(root/'source/source-manifest.json')
    require(digest(manifest) == proposal['source_manifest_hash'], 'Source manifest changed')
    for relative, expected in manifest.items():
        require(sha(source/relative) == expected, 'Executed source differs: '+relative)
    for case in cases:
        if case['preparation']['status'] == 'prepared':
            require(qa_messages(case['sample'], case['preparation'], 'template')[0] == case['expected_messages'],
                    'Rebuilt QA input differs')
    return proposal, cases


def run(root):
    """只加载原3B及数据集适配器；已有结果禁止自动重启/覆盖。"""
    proposal, cases = inputs(root)
    authorization = load(root/'authorization.json')
    require(authorization.get('approved') is True
            and authorization.get('proposal_hash') == proposal['proposal_hash'], 'Missing exact new GPU authorization')
    require(not (root/'results').exists(), 'Do not restart an existing generation directory')
    active = subprocess.check_output(['nvidia-smi', '--query-compute-apps=pid', '--format=csv,noheader'], text=True).strip()
    require(not active, 'GPU already has compute processes')
    from tableqa.models import make_model
    for ds in DATASETS:
        config = proposal['groups'][ds]['qa_model']
        require(config['backend'] == 'local', 'Real study requires local original model')
        for name, expected in proposal['base_identity'].items():
            require(sha(Path(config['model'])/name) == expected, 'Base model identity differs')
        adapter = {name: sha(Path(config['adapter'])/name)
                   for name in ('adapter_config.json', 'adapter_model.safetensors')}
        require(digest(adapter) == proposal['groups'][ds]['adapter_hash'], 'Adapter identity differs')
    (root/'results').mkdir()
    for ds in DATASETS:
        model = TokenAuditedModel(make_model(proposal['groups'][ds]['qa_model']))
        for case in [c for c in cases if c['dataset'] == ds]:
            result = answer(case['sample'], case['preparation'], model, cfg())
            require(len(result['generation_trace']) <= case['max_new_calls'], 'QA call cap exceeded')
            save(root/'results'/f"{ds}-{case['index']:03d}.json", result)
            save(root/'queue-status.json', {'phase': 'answering_fixed_plans', 'dataset': ds,
                                           'completed_in_dataset': case['index']+1})
        del model;gc.collect()
        import torch
        torch.cuda.empty_cache()
    save(root/'queue-status.json', {'phase': 'generation_complete_pending_replay'})


def verify(root, cache, synthetic=False):
    """重建完整QA调用与实际token；合成测试与真实结果分目录、分状态。"""
    from transformers import AutoTokenizer
    from tableqa.models import first_object_end
    proposal, cases = inputs(root)
    tokenizer = AutoTokenizer.from_pretrained(str(cache), local_files_only=True, trust_remote_code=False)
    for name in ('tokenizer.json', 'tokenizer_config.json', 'vocab.json', 'merges.txt'):
        require(sha(cache/name) == proposal['base_identity'][name], 'Verification tokenizer differs')
    folder = 'synthetic-results' if synthetic else 'results'
    paths = {p.name for p in (root/folder).glob('*.json')}
    require(paths == {f"{c['dataset']}-{c['index']:03d}.json" for c in cases}, 'Exact result coverage required')
    calls = 0
    for case in cases:
        result = load(root/folder/f"{case['dataset']}-{case['index']:03d}.json")
        for entry in result['generation_trace']:
            response = entry['response']
            if response is None:
                continue  # Recorded重新校验真实超限/后端异常，失败不剔除。
            require(bool(response.get('synthetic_only')) == synthetic, 'Synthetic/real response scope differs')
            ids = tokenizer.apply_chat_template(entry['messages'], tokenize=True, add_generation_prompt=True)
            require(ids == response['input_token_ids'] and len(ids) <= 3584, 'Actual input token IDs differ')
            output = response['output_token_ids']
            require(0 < len(output) <= 512 and response['output_tokens'] == len(output), 'Actual output IDs differ')
            raw = tokenizer.decode(output, skip_special_tokens=True);end = first_object_end(raw)
            require(response['raw_text'] == raw and response['text'] == (raw[:end] if end is not None else raw),
                    'Actual decoding differs')
        replay = Recorded(result['generation_trace'], tokenizer)
        rebuilt = answer(case['sample'], case['preparation'], replay, cfg());replay.finished()
        stable_equal(rebuilt, result, ['status', 'failure', 'failure_stage', 'upstream_failure', 'answer',
                                      'initial_messages', 'common_preparation_hash', 'method_hash', 'new_teacher_calls'])
        require(result['initial_messages'] == case['expected_messages'], 'Initial input changed')
        trace_equal(rebuilt['generation_trace'], result['generation_trace']);metric_equal(rebuilt['metrics'], result['metrics'])
        require(len(result['generation_trace']) <= case['max_new_calls'], 'Per-question cap exceeded')
        calls += len(result['generation_trace'])
    require(calls <= proposal['max_new_calls'], 'Total call cap exceeded')
    report = {'records_replayed': len(cases), 'recorded_qa_attempts': calls, 'new_model_calls_during_verification': 0,
              'synthetic_only': synthetic, 'accuracy_improvement_proven': False, 'proposal_hash': proposal['proposal_hash']}
    save(root/('synthetic-verification.json' if synthetic else 'independent-replay.json'), report)
    print(json.dumps(report))


def smoke(root, cache):
    """合成答案只验证输入/修复/失败闭环，绝不把分数当模型表现。"""
    from transformers import AutoTokenizer
    from tableqa.models import ReplayModel
    _, cases = inputs(root)
    require(not (root/'synthetic-results').exists(), 'Preserve previous synthetic replay')
    tokenizer = AutoTokenizer.from_pretrained(str(cache), local_files_only=True, trust_remote_code=False)

    class Synthetic(ReplayModel):
        def generate(self, messages):
            response = super().generate(messages);text = response['text']
            ids = tokenizer.apply_chat_template(messages, tokenize=True, add_generation_prompt=True)
            output = tokenizer.encode(text, add_special_tokens=False)
            # Recorded故意只接受local协议；这里只模拟该返回结构，报告明确synthetic。
            return {**response, 'backend': 'local', 'synthetic_only': True, 'raw_text': text,
                    'input_token_ids': ids, 'output_token_ids': output,
                    'input_tokens': len(ids), 'output_tokens': len(output)}

    for case in cases:
        value = {'answer': ['CPU fixture']} if case['dataset'] == 'wikitq' else {'answer': 0}
        result = answer(case['sample'], case['preparation'], Synthetic([value]), cfg())
        save(root/'synthetic-results'/f"{case['dataset']}-{case['index']:03d}.json", result)
    verify(root, cache, synthetic=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=('freeze', 'run', 'verify', 'smoke'))
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--workspace', type=Path, default=Path('.'))
    parser.add_argument('--tokenizer-cache', type=Path)
    args = parser.parse_args();root = args.root.resolve()
    if args.stage == 'freeze':
        freeze(args.workspace.resolve(), root)
    elif args.stage == 'run':
        run(root)
    else:
        require(args.tokenizer_cache is not None, 'Explicit tokenizer cache required')
        (smoke if args.stage == 'smoke' else verify)(root, args.tokenizer_cache.resolve())
