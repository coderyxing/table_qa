"""固定原四集400题的32B回答诊断；freeze/verify无新模型调用。"""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import shutil
import subprocess

from tableqa.data import digest, read_jsonl
from tableqa.fixed_evidence_qa import predict, METHOD
from scripts.run_fixed_context_qa import load, save, sha, require
from scripts.run_component_train_pilot import TokenAuditedModel
from scripts.verify_representation_study import Recorded, stable_equal, trace_equal, metric_equal

DATASETS = ('wikitq', 'tabfact', 'fetaqa', 'hitab')


def freeze(workspace, root):
    """只复制旧QA实际首轮消息；来源答案留在独立评分文件，不进入cases。"""
    from transformers import AutoTokenizer
    require(not root.exists(), 'Preserve previous freeze')
    cache = workspace/'runs/hitab-extension-20261117/teacher-tokenizer'
    for name, item in load(cache/'verification.json')['files'].items():
        require(sha(cache/name) == item['sha256'], 'Teacher tokenizer differs')
    tokenizer = AutoTokenizer.from_pretrained(str(cache), local_files_only=True, trust_remote_code=False)
    cases, groups, scoring = [], {}, {}
    for ds in DATASETS:
        if ds == 'hitab':
            source = workspace/'runs/hitab-teacher-context-v3-20261118/final-verified'
            samples = read_jsonl(source/'samples.jsonl');baseline = read_jsonl(source/'baseline.jsonl')
            protocol = load(source/'protocol.json')
        else:
            source = workspace/'runs/teacher-contract-v3b-20261116/final-verified'/ds
            samples = read_jsonl(source/'samples.jsonl');baseline = read_jsonl(source/'baseline/predictions.jsonl')
            protocol = load(source/'protocol.json')
        require(len(samples) == len(baseline) == 100 and digest(samples) == protocol['samples_hash'], 'Cohort differs')
        require(digest(baseline) == protocol['baseline_hash' if ds == 'hitab' else 'baseline_predictions_hash'],
                'Baseline differs')
        prepared, lengths = 0, []
        for i, (sample, old) in enumerate(zip(samples, baseline)):
            require(old['id'] == sample['id'] and sample['split'] in ('validation', 'dev'), 'Original dev only')
            messages = old['initial_messages']
            if messages is not None:
                require(old['metrics']['qa']['model_calls'] == 1 and old['metrics']['qa']['repairs'] == 0,
                        'Historical QA is not a single-attempt comparison')
                require(messages == old['generation_trace'][0]['messages'], 'Original visible messages differ')
                length = len(tokenizer.apply_chat_template(messages, tokenize=True, add_generation_prompt=True))
                require(length <= 3584, 'Fixed evidence exceeds teacher budget')
                prepared += 1;lengths.append(length)
            else:
                require(old['status'] == 'failed' and old['failure'] is not None, 'Invalid original preparation failure')
            # 模型入口只有已公开消息和任务类型，不携带gold或含gold的source sample。
            cases.append({'id': sample['id'], 'dataset': ds, 'index': i, 'task': sample['task'],
                          'messages': messages, 'upstream_failure': old['failure'] if messages is None else None,
                          'source_preparation_hash': old['common_preparation_hash'],
                          'baseline_hash': digest(old)})
        groups[ds] = {'n': 100, 'new_qa_calls': prepared, 'preserved_upstream_failures': 100-prepared,
                      'max_input_tokens': max(lengths)}
        scoring[ds] = {'samples': samples, 'baseline': baseline}
    require(sum(g['new_qa_calls'] for g in groups.values()) == 349, 'Reviewed diagnostic scope differs')
    hi = load(workspace/'runs/hitab-teacher-context-v3-20261118/final-verified/protocol.json')
    model = deepcopy(hi['teacher_model']);model.update(max_input_tokens=3584, max_new_tokens=512, adapter=None)
    model_files = {n: {'sha256': v['sha256'], 'size': v['size']} for n, v in hi['teacher_identity']['files'].items()}
    root.mkdir(parents=True);files = {}
    for folder in ('tableqa', 'scripts'):
        for path in sorted((workspace/folder).rglob('*.py')):
            relative = path.relative_to(workspace)
            target = root/'source'/relative;target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target);files[relative.as_posix()] = sha(target)
    save(root/'source/source-manifest.json', files)
    save(root/'cases.json', cases);save(root/'scoring-inputs.json', scoring)
    proposal = {'method': METHOD, 'groups': groups, 'model': model, 'model_files': model_files,
                'cases_hash': digest(cases), 'scoring_inputs_hash': digest(scoring), 'source_manifest_hash': digest(files),
                'max_new_qa_calls': 349, 'max_repairs': 0, 'warmup_calls': 0, 'new_plans': False,
                'training': False, 'confirmation': False, 'test': False, 'default_changed': False,
                'interpretation': 'native 32B vs task-adapted 3B on identical old evidence; not size-only causality',
                'authorization_basis': '2026-11-23 user requests all reasonable work to raise dataset scores'}
    proposal['proposal_hash'] = digest(proposal);save(root/'proposal.json', proposal)
    print(json.dumps({'groups': groups, 'max_calls': 349, 'proposal_hash': proposal['proposal_hash']}))


def inputs(root):
    proposal, cases = load(root/'proposal.json'), load(root/'cases.json')
    body = dict(proposal);expected = body.pop('proposal_hash')
    require(digest(body) == expected and digest(cases) == proposal['cases_hash'], 'Frozen scope differs')
    require(digest(load(root/'scoring-inputs.json')) == proposal['scoring_inputs_hash'], 'Scoring sources differ')
    source = Path(__file__).resolve().parents[1]
    manifest = load(root/'source/source-manifest.json')
    require(digest(manifest) == proposal['source_manifest_hash'], 'Source manifest differs')
    for name, expected in manifest.items():
        require(sha(source/name) == expected, 'Executed source differs: '+name)
    return proposal, cases


def run(root):
    proposal, cases = inputs(root)
    approval = load(root/'authorization.json')
    require(approval.get('approved') is True and approval.get('proposal_hash') == proposal['proposal_hash'],
            'Diagnostic authorization differs')
    require(not (root/'results').exists(), 'Do not restart existing model generation')
    require(not subprocess.check_output(['nvidia-smi', '--query-compute-apps=pid', '--format=csv,noheader'],
                                      text=True).strip(), 'GPU is occupied')
    for name, value in proposal['model_files'].items():
        path = Path(proposal['model']['model'])/name
        require(path.stat().st_size == value['size'] and sha(path) == value['sha256'], 'Model identity differs: '+name)
    from tableqa.models import make_model
    model = TokenAuditedModel(make_model(proposal['model']))
    (root/'results').mkdir()
    for i, case in enumerate(cases):
        result = predict(case, model)
        require(len(result['generation_trace']) <= int(case['messages'] is not None), 'Call budget differs')
        save(root/'results'/f'{i:03d}.json', result)
        save(root/'queue-status.json', {'phase': 'answering_fixed_evidence', 'completed': i+1, 'n': len(cases),
                                       'dataset': case['dataset']})
    save(root/'queue-status.json', {'phase': 'generation_complete_pending_replay', 'completed': len(cases)})


def verify(root, cache):
    from transformers import AutoTokenizer
    from tableqa.models import first_object_end
    proposal, cases = inputs(root)
    tokenizer = AutoTokenizer.from_pretrained(str(cache), local_files_only=True, trust_remote_code=False)
    for name in ('tokenizer.json', 'tokenizer_config.json', 'vocab.json', 'merges.txt'):
        require(sha(cache/name) == proposal['model_files'][name]['sha256'], 'Verification tokenizer differs')
    require({p.name for p in (root/'results').glob('*.json')} == {f'{i:03d}.json' for i in range(400)}, 'Exact coverage required')
    calls = 0
    for i, case in enumerate(cases):
        result = load(root/'results'/f'{i:03d}.json')
        for entry in result['generation_trace']:
            response = entry['response']
            if response is None:
                continue
            ids = tokenizer.apply_chat_template(entry['messages'], tokenize=True, add_generation_prompt=True)
            output = response['output_token_ids']
            require(ids == response['input_token_ids'] and len(ids) <= 3584, 'Input IDs differ')
            require(0 < len(output) <= 512 and response['output_tokens'] == len(output), 'Output IDs differ')
            raw = tokenizer.decode(output, skip_special_tokens=True);end = first_object_end(raw)
            require(raw == response['raw_text'] and response['text'] == (raw[:end] if end is not None else raw), 'Decode differs')
        replay = Recorded(result['generation_trace'], tokenizer)
        rebuilt = predict(case, replay);replay.finished()
        stable_equal(rebuilt, result, ['status', 'answer', 'failure', 'failure_stage', 'initial_messages', 'case_hash'])
        trace_equal(rebuilt['generation_trace'], result['generation_trace'])
        metric_equal(rebuilt['metrics']['qa'], result['metrics']['qa'])
        require(len(result['generation_trace']) <= int(case['messages'] is not None), 'Call budget differs')
        calls += len(result['generation_trace'])
    require(calls <= 349, 'Total generation budget differs')
    save(root/'independent-replay.json', {'records_replayed': 400, 'real_qa_attempts': calls,
                                        'new_model_calls_in_verification': 0, 'proposal_hash': proposal['proposal_hash']})
    print('verified400', calls, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=('freeze', 'run', 'verify'))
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
        verify(root, args.tokenizer_cache.resolve())
