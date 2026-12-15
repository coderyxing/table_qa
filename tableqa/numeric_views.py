"""四类操作内的显式数值视图 CPU 候选；不修改旧 number 或默认协议。

模型必须声明完整格式；程序只保证解析和计算，不保证列、单位或范围
符合题意。临时键只在单次排序/筛选/极值中使用，返回原单元格和来源。
"""
from copy import deepcopy
import re

from .core import ExecutionError, execute, number
from .operation_language import FOUR_TYPES, lower_operation

METHOD = 'explicit-numeric-view-cpu-v1'
# 仅识别字面单位，不换算、不把大小写不同的单位当作别名。
# 面积的 ASCII/Unicode 写法须由模型分别声明，禁止悄悄改写原单元格。
UNITS = frozenset(('m', 'km', 'cm', 'mm', 'm2', 'km2', 'm²', 'km²',
                   'kg', 'g', 'mg', 's', 'ms', 'min', 'h', 'Hz', 'kHz', 'MHz', 'GHz'))


def validate_view(spec):
    """空表也先检查参数；单位是允许集合中的字面值，不能充当正则表达式。"""
    if not isinstance(spec, dict):
        raise ExecutionError('numeric_view must be an object')
    if spec.get('kind') == 'unit_suffix':
        if set(spec) != {'kind', 'unit'} or not isinstance(spec['unit'], str) or spec['unit'] not in UNITS:
            raise ExecutionError('unit_suffix requires one supported literal unit')
    elif spec.get('kind') == 'hash_rank':
        if set(spec) != {'kind'}:
            raise ExecutionError('hash_rank accepts no additional parameters')
    else:
        raise ExecutionError('Unsupported explicit numeric view')


def parse_numeric_view(value, spec):
    """完整匹配一个单元格，返回 Decimal 与原字符跨度；不猜测缺失单位。

    unit_suffix 要求数字和声明单位间有空白；裸数字只可作为操作比较常量。
    hash_rank 只接收 #正整数，不接受标签、脚注或混合排名。两者均不静默
    跳过脏数据；是否允许 is_number 返回 False 由调用操作决定。
    """
    validate_view(spec)
    if not isinstance(value, str) or len(value) > 512:
        raise ExecutionError('Numeric view requires a bounded complete string cell')
    if spec['kind'] == 'unit_suffix':
        match = re.fullmatch(r'\s*(?P<number>\S(?:.*?\S)?)\s+' + re.escape(spec['unit']) + r'\s*', value)
    else:
        match = re.fullmatch(r'\s*#(?P<number>[0-9]{1,9})\s*', value)
    if match is None:
        raise ExecutionError('Cell does not match the declared complete numeric format')
    raw = match['number']
    # 百分数是比例，不能叠加物理单位；#排名必须严格为正整数。
    if '%' in raw:
        raise ExecutionError('Percentage cannot carry another declared unit')
    parsed = number(raw)
    if abs(parsed.adjusted()) > 100 or (spec['kind'] == 'hash_rank' and parsed <= 0):
        raise ExecutionError('Numeric view magnitude or rank outside supported bounds')
    return parsed, {'start':match.start('number'), 'end':match.end('number'),
                    'value':raw, 'coordinate_system':'Python Unicode codepoints; end exclusive',
                    'copy_verified':True, 'numeric_value':str(parsed)}


def lower_numeric_operation(operation):
    """保留显式声明的原子形式；空表同样拒绝错误模式、类型和字段。"""
    if not isinstance(operation, dict) or 'numeric_view' not in operation:
        raise ExecutionError('Explicit numeric_view declaration required')
    public = deepcopy(operation)
    spec = public.pop('numeric_view'); validate_view(spec)
    atomic = lower_operation(public, FOUR_TYPES)
    kind = atomic['op']
    if kind not in {'sort', 'filter', 'select'} or (kind == 'select' and atomic.get('mode') != 'extreme'):
        raise ExecutionError('Numeric view supports sortby, filter or extreme only')
    if kind != 'select' and atomic.get('type') != 'number':
        raise ExecutionError('Numeric view requires explicit number type')
    if kind == 'filter' and atomic['cmp'] not in {'eq','ne','gt','ge','lt','le','in','not_in','is_number'}:
        raise ExecutionError('Numeric view requires a numeric comparison')
    if atomic.get('invalid_number', 'error') != 'error':
        raise ExecutionError('Numeric view does not silently skip malformed cells')
    atomic['numeric_view'] = deepcopy(spec)
    return atomic


def execute_numeric_view(state, operation, *, track_evidence=True):
    """事务式执行一个公开动作，返回原格式状态及本次数值解释审计。

    只支持现有 sortby、filter、extreme。旧 lower_operation 仍拒绝
    numeric_view；仅独立新协议接入真实规划/重放，不改训练或第四章。保留并列、当前行序、
    空域、原列值和 lineage。失败时调用者状态不变，不复活被删行。
    """
    atomic = lower_numeric_operation(operation)
    return _execute_with_parser(state, operation, atomic, parse_numeric_view, METHOD, track_evidence)


def _execute_with_parser(state, operation, atomic, parser, method, track_evidence):
    spec = atomic.pop('numeric_view')
    kind = atomic['op']
    column = atomic.get('column')
    if column not in state.columns:
        raise ExecutionError('Numeric view references an unavailable current column')
    work = deepcopy(state)
    temporary = '__numeric_view'
    while temporary in work.columns:
        temporary += '_'
    work.columns.append(temporary)
    audit = []
    for rid, row in zip(work.row_ids, work.rows):
        entry = {'row_id':rid, 'source_column':column, 'source_value':row[column],
                 'source_cells':sorted(work.lineage[rid][column]), 'numeric_view':deepcopy(spec)}
        try:
            parsed, span = parser(row[column], spec)
        except ExecutionError as exc:
            if kind != 'filter' or atomic['cmp'] != 'is_number':
                raise
            # is_number 是显式检测，不是自动丢弃排序或聚合中的脏数据。
            row[temporary] = None
            entry.update(parsed=False, reason=str(exc))
        else:
            row[temporary] = parsed
            entry.update(parsed=True, **span)
        work.lineage[rid][temporary] = set(work.lineage[rid][column])
        audit.append(entry)
    atomic['column'] = temporary
    result = execute(work, atomic, track_evidence)
    result.columns.remove(temporary)
    for rid, row in zip(result.row_ids, result.rows):
        del row[temporary]
        del result.lineage[rid][temporary]
    return result, {'method':method, 'operation':deepcopy(operation), 'extractions':audit,
                    'semantic_correctness':'not_proven', 'range_correctness':'not_proven',
                    'internal_columns_exposed':False}


def execute_numeric_atomic(state, operation, *, evidence=True):
    """供真实原子执行和完整重放共用；不让旧协议自动接受新公开参数。"""
    from .operation_language import FOUR_TYPES_NUMERIC, raise_operation
    public = raise_operation(operation, FOUR_TYPES_NUMERIC)
    return execute_numeric_view(state, public, track_evidence=evidence)
