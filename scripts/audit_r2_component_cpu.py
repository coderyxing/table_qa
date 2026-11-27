"""恢复R2后的分量参数CPU可行性诊断；不模拟模型会选对行域或参数。"""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def audit(workspace, output, schema='v1'):
    from transformers import AutoTokenizer
    from tableqa.data import digest
    if schema == 'mixed-v1':
        from tableqa.r2_mixed_messages import plan_messages, qa_messages, method_spec
    else:
        from tableqa.r2_component_messages import plan_messages, qa_messages, method_spec
    from tableqa.component_feedback import CODES
    from tableqa.component_runtime import predict_component_candidate
    from tableqa.models import ReplayModel

    root = workspace/'runs/r2-restored-train-execution-20261119'
    frozen = root/'final-verified'
    sources = load(frozen/'public-samples.json')
    records = [load(frozen/'results'/f'{i:02d}.json') for i in range(20)]
    replay = load(root/'local-independent-replay.json')
    assert [digest(r) for r in records] == replay['record_hashes']
    assert len(sources) == 20 and replay['complete_replay']
    assert not output.exists(), 'Preserve existing CPU evidence'
    tokenizer = AutoTokenizer.from_pretrained(str(workspace/'runs/hitab-extension-20261117/qa-tokenizer'),
                                            local_files_only=True, trust_remote_code=False)
    tokens = lambda messages: len(tokenizer.apply_chat_template(messages, tokenize=True, add_generation_prompt=True))
    cases = []
    for source, record in zip(sources, records):
        sample = source['public_sample']
        assert record['sample_hash'] == digest(sample)
        initial = plan_messages(sample)
        repairs = []
        for code in CODES:
            # 构造同样公开的短反馈，覆盖最末允许步骤；不放入真实答案。
            messages = deepcopy(initial)
            payload = json.loads(messages[1]['content'])
            payload['repair_feedback'] = {'code': code, 'step': 7}
            from tableqa.component_messages import dump
            messages[1]['content'] = dump(payload)
            repairs.append(tokens(messages))
        original_qa = next(e['messages'] for e in record['generation_trace'] if e['phase'] == 'qa')
        unchanged, original_trace = qa_messages(sample, record['operations'])
        assert original_qa == unchanged, 'Noncomponent QA must exactly preserve actual R2 messages'
        assert original_trace == record['execution_trace'], 'Existing execution traces must stay unchanged'
        payload = json.loads(original_qa[1]['content'])
        evidence = payload['evidence']
        item = {'id': sample['id'], 'source_sample_hash': source['source_sample_hash'],
                'initial_plan_tokens': tokens(initial), 'max_repair_tokens': max(repairs),
                'original_qa_exact': True, 'scope_correctness': 'not_proven',
                'model_parameter_selection_tested': False}
        columns = [(i, c) for i, c in enumerate(evidence['columns']) if c['header'] == 'Overall']
        if len(evidence['rows']) < 2 or len(columns) != 1:
            item['probe_status'] = 'not_probed_no_unique_multirow_overall'
            cases.append(item)
            continue
        index, column = columns[0]
        values = [row['values'][index] for row in evidence['rows']]
        shapes = []
        for value in values:
            match = re.fullmatch(r'([0-9]+)([-–−:])([0-9]+)(?:\2([0-9]+))?', value) if isinstance(value, str) else None
            shapes.append((match[2], 3 if match[4] else 2) if match else None)
        if None in shapes or len({s[0] for s in shapes}) != 1 or (schema == 'v1' and len(set(shapes)) != 1):
            item['probe_status'] = 'not_probed_mixed_or_invalid_tuple_shape'
            cases.append(item)
            continue
        delimiter = shapes[0][0]
        allowed = sorted({s[1] for s in shapes})
        parts = max(allowed)
        aggregates = []
        for i in range(parts):
            declaration = {'delimiter': delimiter, 'index': i, 'label': f'part_{i}'}
            if schema == 'mixed-v1':
                declaration['allowed_parts'] = allowed
                if i >= min(allowed):
                    declaration['missing_value'] = 0
            else:
                declaration['parts'] = parts
            aggregates.append({'fn': 'sum', 'column': column['column'], 'as': f'part_{i}', 'component': declaration})
        # 离线构造的探针，不是教师新输出，也不作为新训练轨迹。
        probe = deepcopy(record['operations'][:-1]) + [
            {'op': 'Groupby_or_sortby_column', 'mode': 'groupby', 'by': [], 'aggregations': aggregates},
            deepcopy(record['operations'][-1])]
        messages, trace = qa_messages(sample, probe)
        actual = json.loads(messages[1]['content'])['evidence']['rows'][0]['values']
        expected = [sum(int(value.split(delimiter)[i]) if i < len(value.split(delimiter)) else 0
                        for value in values) for i in range(parts)]
        assert actual == expected
        result = predict_component_candidate(sample, ReplayModel([{'operations': probe}]),
            ReplayModel([{'answer': 'CPU parameter-feasibility fixture only.'}]),
            tokenizers={'plan': tokenizer, 'qa': tokenizer},
            plan_variant='r2_mixed' if schema == 'mixed-v1' else 'r2_component')
        assert result['status'] == 'ok' and result['execution_trace'] == trace
        item.update(probe_status='synthetic_parameter_probe_passed', selected_row_ids=[r['row_id'] for r in evidence['rows']],
                    component_totals=actual, probe_plan=probe, qa_tokens=tokens(messages),
                    allowed_parts=allowed, explicit_zero_assumption_used=len(allowed)>1,
                    model_calls=0, synthetic_replay_calls=result['metrics']['model_calls'])
        cases.append(item)
    output.mkdir(parents=True)
    code = ['tableqa/r2_component_messages.py', 'tableqa/component_runtime.py',
            'tableqa/component_messages.py', 'tableqa/component_chain.py',
            'tableqa/component_aggregation.py', 'tableqa/r2_messages.py',
            'tableqa/r2_legacy_prompts.py', 'scripts/audit_r2_component_cpu.py']
    if schema == 'mixed-v1':
        code += ['tableqa/mixed_component.py', 'tableqa/r2_mixed_messages.py']
    report = {'method': method_spec(), 'questions': len(cases), 'original_qa_messages_exact': len(cases),
              'cases': cases, 'max_plan_tokens': max(x['initial_plan_tokens'] for x in cases),
              'max_repair_tokens': max(x['max_repair_tokens'] for x in cases),
              'initial_overflow': sum(x['initial_plan_tokens'] > 3584 for x in cases),
              'new_real_model_calls': 0, 'new_training_records': 0, 'human_review_complete': 0,
              'accuracy_improvement_proven': False,
              'scope': 'offline synthetic parameters on existing train-selected domains; no semantic or model-selection claim',
              'source_hashes': {name: hashlib.sha256((workspace/name).read_bytes()).hexdigest() for name in code}}
    (output/'verification.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps({k: v for k, v in report.items() if k not in ('cases', 'method', 'source_hashes')}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, default=Path('.'))
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--schema', choices=['v1','mixed-v1'], default='v1')
    args = parser.parse_args()
    audit(args.workspace.resolve(), args.output.resolve(), args.schema)
