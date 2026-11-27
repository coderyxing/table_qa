"""独立mixed-v2修复：无效的冗余零策略只告警，不误拒可执行计划。

旧mixed-v1保留。此版本仍先验证完整元组；缺失项只有明确声明零时
才计算为零。对始终存在的分量，冗余策略从不参与数据计算。
"""
from copy import deepcopy

from .component_aggregation import _execute_component_groupby
from .core import ExecutionError
from .mixed_component import mixed_spec, parse_mixed_component

METHOD = 'explicit-mixed-component-policy-cpu-v2'


def policy_spec(spec):
    """校验字段及零的类型；只取消对无效冗余声明的额外拒绝。"""
    if isinstance(spec, dict) and 'missing_value' in spec:
        if type(spec['missing_value']) is not int or spec['missing_value'] != 0:
            raise ExecutionError('Only an explicitly declared integer zero is supported for an absent component')
        without_policy = deepcopy(spec)
        without_policy.pop('missing_value')
        mixed_spec(without_policy)
    else:
        mixed_spec(spec)


def redundant_policy(spec):
    """调用前已校验参数；仅识别所有允许长度都包含该索引的情形。"""
    return 'missing_value' in spec and spec['index'] < min(spec['allowed_parts'])


def parse_policy_component(value, spec):
    """保留全部旧数据验证；忽略未生效策略时如实留下审计标记。"""
    policy_spec(spec)
    normalized = deepcopy(spec)
    redundant = redundant_policy(spec)
    if redundant:
        normalized.pop('missing_value')
    result, span = parse_mixed_component(value, normalized)
    if redundant:
        span = {**span, 'redundant_missing_value_ignored': 0}
    return result, span


def execute_policy_groupby(state, operation):
    """事务、列依赖及来源沿用执行骨架，不改变传入参数或原表。"""
    result, audit = _execute_component_groupby(state, operation, policy_spec, parse_policy_component, METHOD)
    audit['redundant_missing_value_outputs'] = [
        agg['as'] for agg in operation['aggregations']
        if 'component' in agg and redundant_policy(agg['component'])]
    return result, audit
