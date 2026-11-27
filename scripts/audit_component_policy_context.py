"""只用已归档教师回复检验CPU修复与QA输入，不产生反事实模型答案。"""
import argparse
import hashlib
import json
from pathlib import Path


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def main(workspace, output):
    from transformers import AutoTokenizer
    from tableqa.data import digest
    from tableqa.component_chain import run_component_chain
    from tableqa.component_runtime import strict_object
    from tableqa.core import TableState, ExecutionError
    from tableqa.r2_policy_messages import plan_messages, qa_messages, method_spec
    from tableqa.component_feedback import CODES
    from tableqa.component_messages import dump

    root = workspace/'runs/r2-mixed-train-execution-20261120/final-verified'
    sources = load(root/'public-samples.json')
    rows = [load(root/'results'/f'{i:02d}.json') for i in range(20)]
    checked = load(root/'independent-replay.json')
    assert checked['complete_replay'] and [digest(x) for x in rows] == checked['record_hashes']
    assert not output.exists(), 'Preserve existing CPU evidence'
    tokenizers = {}
    for phase, name in [('plan', 'teacher'), ('qa', 'qa')]:
        cache = workspace/f'runs/hitab-extension-20261117/{name}-tokenizer'
        for filename, item in load(cache/'verification.json')['files'].items():
            assert hashlib.sha256((cache/filename).read_bytes()).hexdigest() == item['sha256']
        tokenizers[phase] = AutoTokenizer.from_pretrained(str(cache), local_files_only=True, trust_remote_code=False)
    count = lambda messages, phase: len(tokenizers[phase].apply_chat_template(messages, tokenize=True, add_generation_prompt=True))
    cases = []
    for source, record in zip(sources, rows):
        sample = source['public_sample']
        assert digest(sample) == record['sample_hash']
        messages = plan_messages(sample)
        lengths = []
        for code in CODES:
            payload = json.loads(messages[1]['content'])
            payload['repair_feedback'] = {'code': code, 'step': 7}
            lengths.append(count([messages[0], {'role': 'user', 'content': dump(payload)}], 'plan'))
        case = {'id': sample['id'], 'sample_hash': record['sample_hash'],
                'plan_tokens': count(messages, 'plan'), 'max_plan_repair_tokens': max(lengths),
                'selected_recorded_attempt': None, 'model_selection_tested': False}
        # 仅按可执行性扫描既有回复，不看参考答案或哪条QA答得更好。
        # 这不是重跑教师，也不能推断它在新提示下会产生同一回复。
        for index, entry in enumerate(e for e in record['generation_trace'] if e['phase'] == 'plan'):
            try:
                value = strict_object(entry['response']['text'])
                if set(value) != {'operations'}:
                    continue
                operations = value['operations']
                state, trace = run_component_chain(TableState.from_table(sample['table']), operations, component_schema='mixed-v2')
            except (ExecutionError, ValueError, KeyError, TypeError):
                continue
            result, a = qa_messages(sample, operations, 'result_only')
            context, b = qa_messages(sample, operations, 'source_rows')
            assert a == b == trace
            first = json.loads(result[1]['content'])
            second = json.loads(context[1]['content'])
            context_payload = second.pop('source_context', None)
            assert first == second, 'Computed results must not change when adding source context'
            case.update(selected_recorded_attempt=index, operations=operations, result_only_messages=result,
                        source_context_messages=context, result_qa_tokens=count(result, 'qa'),
                        context_qa_tokens=count(context, 'qa'), source_context=context_payload,
                        final_state=state.view())
            previous_qa = [e['messages'] for e in record['generation_trace'] if e['phase'] == 'qa']
            if previous_qa and operations == record['operations']:
                case['previous_result_only_qa_exact'] = result == previous_qa[0]
                assert case['previous_result_only_qa_exact']
            break
        cases.append(case)
    result = {'questions': 20, 'scope': 'CPU recorded-plan inventory only; no new teacher or QA outputs',
              'result_only_method': method_spec('result_only'), 'context_method': method_spec('source_rows'),
              'recorded_plan_prepared': sum(c['selected_recorded_attempt'] is not None for c in cases),
              'unchanged_recorded_qa': sum(c.get('previous_result_only_qa_exact', False) for c in cases),
              'max_plan_tokens': max(c['plan_tokens'] for c in cases),
              'max_plan_repair_tokens': max(c['max_plan_repair_tokens'] for c in cases),
              'max_context_qa_tokens': max(c.get('context_qa_tokens', 0) for c in cases),
              'budget_overflow': [c['id'] for c in cases if max(c['plan_tokens'], c['max_plan_repair_tokens'], c.get('context_qa_tokens', 0)) > 3584],
              'cases': cases, 'new_real_calls': 0, 'new_qa_predictions': 0,
              'human_review_complete': 0, 'training_approved': 0, 'accuracy_improvement_proven': False}
    code = ['tableqa/component_policy.py', 'tableqa/component_context.py', 'tableqa/r2_policy_messages.py',
            'tableqa/component_messages.py', 'tableqa/component_chain.py', 'tableqa/component_runtime.py',
            'scripts/audit_component_policy_context.py']
    result['source_hashes'] = {name: hashlib.sha256((workspace/name).read_bytes()).hexdigest() for name in code}
    output.mkdir(parents=True)
    (output/'verification.json').write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps({k: v for k, v in result.items() if k not in ('cases', 'source_hashes', 'result_only_method', 'context_method')}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, default=Path('.'))
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    main(args.workspace.resolve(), args.output.resolve())
