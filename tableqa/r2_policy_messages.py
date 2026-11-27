"""mixed-v2的独立CPU候选；参数修复与同来源上下文分成两个明确配置。"""
from .component_chain import POLICY_METHOD
from .component_messages import qa_messages as computed_qa
from .data import digest
from .r2_messages import plan_messages as r2_plan, qa_messages as r2_qa
from .r2_mixed_messages import plan_messages as mixed_plan, method_spec as mixed_method
from .r2_legacy_prompts import QA_SYSTEM

NOTICE = ('\nA redundant missing_value:0 on an always-present component is ignored and audited. '
          'It never permits replacing a dirty cell or an undeclared absent component.\n')
CONTEXT_NOTICE = ('\nsource_context contains original rows contributing to the retained computed result, '
                  'with by_result_row provenance. Use it for years and descriptive details. '
                  'It is not a second total; do not add raw rows to computed totals again. '
                  'Only state dates and other facts supported by the supplied evidence.\n')


def check_view(view):
    if view not in ('result_only', 'source_rows'):
        raise ValueError('Unknown explicit computation evidence view')


def method_spec(view='result_only'):
    check_view(view)
    value = {'method': 'r2-component-policy-cpu-v2', 'parent': mixed_method(),
             'component_schema': 'mixed-v2', 'chain_method': POLICY_METHOD,
             'plan_notice': digest(NOTICE), 'qa_system': digest(QA_SYSTEM), 'view': view,
             'context_notice': digest(CONTEXT_NOTICE) if view == 'source_rows' else None,
             'source_selection': 'final result root lineage only; no reference or scanned-cell union'}
    return {**value, 'method_hash': digest(value)}


def plan_messages(sample, view='result_only'):
    """两种QA配置使用相同规划提示，便于独立检验上下文视图。"""
    check_view(view)
    messages = mixed_plan(sample)
    messages[0]['content'] += NOTICE
    return messages


def qa_messages(sample, operations, view='result_only'):
    """重放原表而非信任外部缓存；非分量计划维持原R2消息。"""
    check_view(view)
    r2_plan(sample)
    extended = isinstance(operations, list) and any(
        isinstance(op, dict) and isinstance(op.get('aggregations'), list)
        and any(isinstance(a, dict) and 'component' in a for a in op['aggregations'])
        for op in operations)
    if not extended:
        return r2_qa(sample, operations)
    messages, trace = computed_qa(sample, operations, component_schema='mixed-v2',
                                  include_source_context=view == 'source_rows')
    messages[0]['content'] = QA_SYSTEM + (CONTEXT_NOTICE if view == 'source_rows' else '')
    return messages, trace
