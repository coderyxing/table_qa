"""固定归档计划的QA诊断；只把真实QA调用计为新生成，不冒充新教师推理。"""
from copy import deepcopy

from .component_feedback import VERSION
from .component_runtime import predict_component_candidate
from .data import digest
from .models import ReplayModel
from .r2_policy_messages import qa_messages, method_spec as context_method


def method_spec(variant='r2_policy_context'):
    if variant=='r2_policy_context':
        qa_method=context_method('source_rows');name='fixed-recorded-plan-context-qa-v1'
    elif variant=='r2_scope_contract':
        from .scope_contract import method_spec as scope_spec
        qa_method=scope_spec();name='fixed-recorded-plan-scope-qa-v1'
    else:raise ValueError('Unknown fixed QA protocol')
    value = {'method': name, 'qa': qa_method,
             'feedback_version': VERSION, 'teacher': 'recorded input only; no new inference',
             'budget': 'one repair shared with recorded plan; max two new QA calls'}
    return {**value, 'method_hash': digest(value)}


def run_fixed_qa(sample, operations, model, *, plan_repairs_used, tokenizer=None, variant='r2_policy_context'):
    """先重放原表检查计划，再用公共运行闭环验证回答和共享修复预算。

    内部ReplayModel仅作为固定参数输入传递，不计入新模型调用或成本；
    对外只保存真实QA轨迹。不能将此诊断称为新教师端到端实验。
    """
    if type(plan_repairs_used) is not int or plan_repairs_used not in (0, 1):
        raise ValueError('Recorded plan repair use must be integer zero or one')
    identity=method_spec(variant)
    if variant=='r2_scope_contract':
        from .scope_contract import qa_messages as scoped_qa
        messages, expected_trace=scoped_qa(sample,operations)
    else:messages, expected_trace = qa_messages(sample, operations, 'source_rows')
    result = predict_component_candidate(sample, ReplayModel([{'operations': deepcopy(operations)}]), model,
        tokenizers={'qa': tokenizer} if tokenizer is not None else None,
        plan_variant=variant, initial_repairs=plan_repairs_used)
    entries = [e for e in result['generation_trace'] if e['phase'] == 'qa']
    if result['operations'] != operations or result['execution_trace'] != expected_trace:
        raise ValueError('Fixed recorded plan execution differs')
    if entries and entries[0]['messages'] != messages:
        raise ValueError('Actual first QA messages differ from fixed input')
    if len(entries) > 2-plan_repairs_used:
        raise ValueError('New QA calls exceed remaining shared repair budget')

    def tokens(key):
        if any(e['response'] is None or e['response'].get(key) is None for e in entries):
            return None
        return sum(e['response'][key] for e in entries)

    return {'id': sample['id'], 'sample_hash': digest(sample), 'method': identity,
            'scope': 'fixed recorded plan QA diagnostic; not new teacher inference',
            'operations': deepcopy(operations), 'fixed_plan_hash': digest(operations),
            'execution_trace': result['execution_trace'], 'status': result['status'],
            'answer': result['answer'], 'failure': result['failure'],
            'qa_generation_trace': entries,
            'qa_budget_checks': [c for c in result['budget_checks'] if c['phase'] == 'qa'],
            'plan_repairs_reused': plan_repairs_used,
            'new_repairs': result['metrics']['repairs']-plan_repairs_used,
            'new_model_calls': len(entries), 'new_input_tokens': tokens('input_tokens'),
            'new_output_tokens': tokens('output_tokens'),
            'new_model_seconds': result['metrics']['phase_model_seconds'].get('qa', 0.),
            'new_teacher_calls': 0, 'training_approved': False,
            'semantic_correctness': 'not_proven'}
