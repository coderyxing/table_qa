"""显式分量聚合候选的独立CPU全链执行，不接入历史推理/训练协议。"""
from copy import deepcopy

from .component_aggregation import component_spec, execute_component_groupby
from .core import ExecutionError, execute, validate_plan
from .operation_language import FOUR_TYPES, lower_operation

METHOD = 'explicit-component-chain-cpu-v1'
MIXED_METHOD = 'explicit-mixed-component-chain-cpu-v1'
POLICY_METHOD = 'explicit-mixed-component-policy-chain-cpu-v2'


def run_component_chain(state, operations, *, component_schema='v1'):
    """先检查完整链依赖，再执行至QA边界；失败不修改输入状态。

    操作名仍限定四类，最多8步。此入口不处理模型调用/修复/分块，
    requires_feedback=true必须交给未来完整协议，不能静默忽略交互。
    """
    if component_schema == 'v1':
        validate_component, execute_groupby = component_spec, execute_component_groupby
    elif component_schema == 'mixed-v1':
        from .mixed_component import mixed_spec, execute_mixed_groupby
        validate_component, execute_groupby = mixed_spec, execute_mixed_groupby
    elif component_schema == 'mixed-v2':
        from .component_policy import policy_spec, execute_policy_groupby
        validate_component, execute_groupby = policy_spec, execute_policy_groupby
    else:
        raise ExecutionError('Unknown explicit component schema')
    if not isinstance(operations, list) or not 1 <= len(operations) <= 8:
        raise ExecutionError('Component chain requires 1 to 8 operations')
    public = deepcopy(operations)
    atomic = []
    extended = []
    for i, operation in enumerate(public):
        try:
            if not isinstance(operation, dict):
                raise ExecutionError('Operation must be an object')
            if operation.get('requires_feedback') is True:
                raise ExecutionError('CPU chain cannot bypass required feedback')
            base = deepcopy(operation)
            has_component = False
            for agg in base.get('aggregations', []) if isinstance(base.get('aggregations', []), list) else []:
                if isinstance(agg, dict) and 'component' in agg:
                    validate_component(agg.pop('component'))
                    if operation.get('op') != 'Groupby_or_sortby_column' or operation.get('mode') != 'groupby':
                        raise ExecutionError('Component requires groupby')
                    if agg.get('fn') == 'count':
                        raise ExecutionError('Count does not accept component extraction')
                    has_component = True
            atomic.append(lower_operation(base, FOUR_TYPES))
            extended.append(has_component)
        except ExecutionError as exc:
            exc.operation_index = i
            raise
    if atomic[-1]['op'] != 'abstract':
        raise ExecutionError('Component chain must end at the QA abstraction boundary')
    validate_plan(state, atomic)
    trace = []
    current = state
    for i, (operation, lowered, has_component) in enumerate(zip(public, atomic, extended)):
        before = current
        try:
            if has_component:
                current, audit = execute_groupby(current, operation)
            else:
                current, audit = execute(current, lowered), None
        except ExecutionError as exc:
            exc.operation_index = i
            raise
        step = {'operation': operation, 'before': deepcopy(before.view()),
                'after': deepcopy(current.view()), 'evidence': sorted(current.evidence)}
        if audit is not None:
            step['component_audit'] = audit
        trace.append(step)
    return current, trace
