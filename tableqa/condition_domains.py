"""独立CPU契约：显式区分输入域与输出域，不改变旧实验行域语义。

声明仍须外部审核。执行一致性不证明题意理解正确；未解析声明不得静默
变成“通过”。本模块未注册默认推理，也不会自动把旧row_domains转换为输出域。
"""
from .contracts import ContractError, input_row_ids
from .core import ExecutionError, run_plan, validate_plan

VERSION = 'condition-input-output-domains-cpu-v1'


def validate_domains(tracker, declarations, source_row_ids):
    """所有条件必须有显式状态，范围只允许原表行ID；None表示未声明该侧。"""
    if not isinstance(source_row_ids, frozenset) or any(not isinstance(r, str) for r in source_row_ids):
        raise ContractError('Original source row IDs must be an explicit frozenset')
    if not isinstance(declarations, list):
        raise ContractError('Explicit domain declarations required')
    result = {}
    for item in declarations:
        if not isinstance(item, dict) or set(item) != {'condition_id','status','input_rows','output_rows'}:
            raise ContractError('Domain declaration requires exact input/output/status fields')
        key = item['condition_id']
        if not isinstance(key, str) or key in result:
            raise ContractError('Domain condition IDs must be unique')
        if item['status'] != 'resolved':
            raise ContractError(f'Unresolved domain declaration: {key}')
        ranges = {}
        for side in ('input_rows','output_rows'):
            rows = item[side]
            if rows is not None:
                if (not isinstance(rows, list) or any(not isinstance(r, str) for r in rows)
                    or len(set(rows)) != len(rows) or not set(rows) <= source_row_ids):
                    raise ContractError(f'Invalid original-source {side}: {key}')
                rows = frozenset(rows)
            ranges[side] = rows
        if all(v is None for v in ranges.values()):
            raise ContractError(f'Resolved declaration needs an explicit range: {key}')
        result[key] = ranges
    if set(result) != {c.key for c in tracker.conditions}:
        raise ContractError('Domain declarations must cover exactly all condition IDs')
    return result


def run_domain_contracted_block(state, operations, tracker, *, declarations, source_row_ids, evidence=True):
    """先校验输入域，真实执行后再校验输出域；整块成功才返回新状态及跟踪器。"""
    domains = validate_domains(tracker, declarations, source_row_ids)
    validate_plan(state, operations)
    current, working, trace = state, tracker, []
    for index, operation in enumerate(operations):
        try:
            next_tracker, matched = working.before_operation(current, operation)
            before = input_row_ids(current)
            for key in matched:
                expected = domains[key]['input_rows']
                if expected is not None and before != expected:
                    raise ContractError(f'Condition {key} has an incorrect explicit input row domain')
            candidate, steps = run_plan(current, [operation], dependency=False, evidence=evidence)
            after = input_row_ids(candidate)
            for key in matched:
                expected = domains[key]['output_rows']
                if expected is not None and after != expected:
                    raise ContractError(f'Condition {key} has an incorrect explicit output row domain')
        except ExecutionError as exc:
            exc.operation_index = index
            raise
        current, working = candidate, next_tracker
        steps[0]['condition_domains'] = {'version': VERSION, 'matched': sorted(matched),
                                       'input_row_ids': sorted(before), 'output_row_ids': sorted(after)}
        trace.extend(steps)
    return current, working, trace
