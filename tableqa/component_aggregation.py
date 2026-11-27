"""独立CPU候选：四类groupby的显式分量聚合；默认推理协议尚未接入。

模型声明分量，程序只验证与计算；标签不证明胜负含义或题意范围。
临时数值列属于本次算子内部实现，不形成第五种公开操作或额外模型步骤。
"""
from copy import deepcopy
import re

from .core import ExecutionError, execute, aggregate_parameters, reads
from .operation_language import FOUR_TYPES, lower_operation
from .semantic_columns import extract_span

METHOD = 'explicit-component-groupby-cpu-v1'


def component_spec(spec):
    """所有参数在扫描前校验；空行域不能绕过非法声明。"""
    if not isinstance(spec, dict) or set(spec) != {'delimiter', 'parts', 'index', 'label'}:
        raise ExecutionError('Component needs delimiter, parts, index and label')
    if spec['delimiter'] not in ('-', '–', '−', ':'):
        raise ExecutionError('Unsupported component delimiter')
    if type(spec['parts']) is not int or spec['parts'] not in (2, 3):
        raise ExecutionError('Component parts must be 2 or 3')
    if type(spec['index']) is not int or not 0 <= spec['index'] < spec['parts']:
        raise ExecutionError('Component index outside declared tuple')
    if not isinstance(spec['label'], str) or not spec['label'].strip() or len(spec['label']) > 64:
        raise ExecutionError('Component requires a bounded explicit label')


def parse_component(value, spec):
    """只接受完整非负整数元组；不把年份、比分自动解释为战绩。"""
    component_spec(spec)
    if not isinstance(value, str) or len(value) > 8192:
        raise ExecutionError('Component requires a bounded string cell')
    parts = value.split(spec['delimiter'])
    if len(parts) != spec['parts'] or any(not re.fullmatch(r'\s*[0-9]{1,9}\s*', p) for p in parts):
        raise ExecutionError('Expected complete unsigned integer tuple; no missing fields or suffixes')
    span = extract_span(value, 'split', spec['index'], spec['delimiter'])
    return int(span['value']), span


def execute_component_groupby(state, operation):
    """返回新状态及本算子的来源审计；任何失败均不修改调用者状态。

    仅此独立入口接受component。旧lower_operation仍拒绝该新增参数，
    在协议/提示/训练身份单独冻结前不得把候选混入历史推理。
    """
    return _execute_component_groupby(state, operation, component_spec, parse_component, METHOD)


def _execute_component_groupby(state, operation, validate_spec, parse_value, method):
    """共用事务式执行骨架；各版本入口显式提供校验器，不自动猜测协议。"""
    if not isinstance(operation, dict) or operation.get('op') != 'Groupby_or_sortby_column' or operation.get('mode') != 'groupby':
        raise ExecutionError('Component candidate accepts the existing groupby operation only')
    public = deepcopy(operation)
    aggregates = public.get('aggregations')
    if not isinstance(aggregates, list) or any(not isinstance(a, dict) for a in aggregates):
        raise ExecutionError('Invalid component aggregation list')
    declarations = {}
    for i, agg in enumerate(aggregates):
        if 'component' in agg:
            spec = agg.pop('component')
            validate_spec(spec)
            if agg.get('fn') == 'count':
                raise ExecutionError('Count does not accept component extraction')
            declarations[i] = spec
    if not declarations:
        raise ExecutionError('Use the unchanged scalar executor when no component is declared')
    atomic = lower_operation(public, FOUR_TYPES)
    aggregate_parameters(atomic)
    if not reads(atomic) <= set(state.columns):
        raise ExecutionError('Component aggregation references unavailable columns')
    work = deepcopy(state)
    reserved = set(work.columns) | {a['as'] for a in aggregates}
    audit = []
    for i, spec in declarations.items():
        source_column = aggregates[i]['column']
        temporary = f'__component_{i}'
        while temporary in reserved:
            temporary += '_'
        reserved.add(temporary)
        work.columns.append(temporary)
        for rid, row in zip(work.row_ids, work.rows):
            value, span = parse_value(row[source_column], spec)
            row[temporary] = value
            work.lineage[rid][temporary] = set(work.lineage[rid][source_column])
            audit.append({'row_id': rid, 'source_column': source_column,
                          'source_cells': sorted(work.lineage[rid][source_column]),
                          'output_column': aggregates[i]['as'], 'component': deepcopy(spec),
                          'source_value': row[source_column], 'numeric_value': value,
                          'span_scope': 'current_source_cell', **span})
        atomic['aggregations'][i]['column'] = temporary
    result = execute(work, atomic)
    return result, {'method': method, 'operation': deepcopy(operation),
                    'input_row_ids': list(state.row_ids), 'input_columns': list(state.columns),
                    'extractions': audit, 'semantic_correctness': 'not_proven',
                    'range_correctness': 'not_proven', 'internal_columns_exposed': False}
