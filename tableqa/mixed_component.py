"""独立CPU协议：显式允许多种完整元组长度，不更改旧component含义。

二段战绩是否代表零平局属于调用者的语义声明，执行器不自行决定。
没有字符来源的零使用独立审计类型，不伪造复制跨度。
"""
import re

from .component_aggregation import _execute_component_groupby
from .core import ExecutionError
from .semantic_columns import extract_span

METHOD = 'explicit-mixed-component-groupby-cpu-v1'


def mixed_spec(spec):
    """在空行域扫描前同样检查长度、索引和缺失策略。"""
    required = {'delimiter', 'allowed_parts', 'index', 'label'}
    if not isinstance(spec, dict) or not required <= set(spec) <= required | {'missing_value'}:
        raise ExecutionError('Mixed component needs delimiter, allowed_parts, index and label')
    if spec['delimiter'] not in ('-', '–', '−', ':'):
        raise ExecutionError('Unsupported component delimiter')
    allowed = spec['allowed_parts']
    if (not isinstance(allowed, list) or not 1 <= len(allowed) <= 2
            or any(type(n) is not int or n not in (2, 3) for n in allowed)
            or allowed != sorted(set(allowed))):
        raise ExecutionError('allowed_parts must be a sorted unique list drawn from 2 and 3')
    if type(spec['index']) is not int or not 0 <= spec['index'] < max(allowed):
        raise ExecutionError('Mixed component index outside declared tuple lengths')
    if not isinstance(spec['label'], str) or not spec['label'].strip() or len(spec['label']) > 64:
        raise ExecutionError('Component requires a bounded explicit label')
    if 'missing_value' in spec:
        if type(spec['missing_value']) is not int or spec['missing_value'] != 0:
            raise ExecutionError('Only an explicitly declared integer zero is supported for an absent component')
        if spec['index'] < min(allowed):
            raise ExecutionError('missing_value cannot be declared for an always-present component')


def parse_mixed_component(value, spec):
    """先校验完整单元格，再判断索引缺失；空值、N/A、残缺串不补零。"""
    mixed_spec(spec)
    if not isinstance(value, str) or len(value) > 8192:
        raise ExecutionError('Mixed component requires a bounded string cell')
    fields = value.split(spec['delimiter'])
    if len(fields) not in spec['allowed_parts'] or any(not re.fullmatch(r'\s*[0-9]{1,9}\s*', x) for x in fields):
        raise ExecutionError('Expected complete unsigned integer tuple with an explicitly allowed length')
    if spec['index'] >= len(fields):
        if 'missing_value' not in spec:
            raise ExecutionError('Absent tuple component requires explicit missing_value')
        return 0, {'start': None, 'end': None, 'value': None,
                   'coordinate_system': 'no copied span; explicit missing-component declaration',
                   'span_scope': 'declared_missing_component', 'copy_verified': False,
                   'value_origin': 'declared_missing_component', 'declared_missing_value': 0,
                   'observed_parts': len(fields), 'semantic_correctness': 'not_proven'}
    span = extract_span(value, 'split', spec['index'], spec['delimiter'])
    return int(span['value']), {**span, 'value_origin': 'copied_component', 'observed_parts': len(fields)}


def execute_mixed_groupby(state, operation):
    """仅此入口接受allowed_parts；来源、回滚、依赖与旧事务式执行器一致。"""
    return _execute_component_groupby(state, operation, mixed_spec, parse_mixed_component, METHOD)
