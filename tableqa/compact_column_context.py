"""列上下文的无损候选载荷：可见原行用引用，不可见时用坐标矩阵。

完整声明与SHA仍在审计侧保存，不把重复证明字段放入模型上下文。
这只是序列化变化，不改变结构规则、原表、筛选结果或训练目标。
尚未接入默认管线，不批准任何训练或GPU评测。
"""
from copy import deepcopy
import json

from .column_context import attach_to_qa, build_context
from .data import digest
from .header_structure import infer_structure


REFERENCE_FORMAT = 'visible-column-context-reference-v1'
ARRAY_FORMAT = 'source-column-context-array-v1'


def expected_matrix(sample, declared, columns):
    """先用既有绑定检查校验声明，再按原坐标读取；不从题目/参考推导值。"""
    build_context(sample, declared, columns)
    return {'row_ids': [f'r{r}' for r in declared['context_rows']], 'columns': list(columns),
            'values': [[deepcopy(sample['table']['rows'][r][int(c[1:])]) for c in columns]
                       for r in declared['context_rows']]}


def expand_context(context, evidence):
    """两种表示都还原为同一有序坐标矩阵；引用缺失或形状不符直接报错。"""
    common = {'format', 'row_ids', 'role'}
    if (not isinstance(context, dict) or context.get('role') != 'header_candidate' or
            not isinstance(context.get('row_ids'), list) or not context['row_ids'] or
            any(not isinstance(r, str) for r in context['row_ids']) or
            len(context['row_ids']) != len(set(context['row_ids']))):
        raise ValueError('Context is not labelled as a structural candidate')
    if (not isinstance(evidence, dict) or not isinstance(evidence.get('columns'), list) or
            any(not isinstance(c, dict) or not isinstance(c.get('column'), str) for c in evidence['columns'])):
        raise ValueError('Expected explicit evidence columns')
    if context.get('format') == REFERENCE_FORMAT and set(context) == common:
        columns = [c['column'] for c in evidence['columns']]
        rows = evidence.get('rows', [])
        index = {r['row_id']: r['values'] for r in rows}
        if len(index) != len(rows) or any(r not in index for r in context['row_ids']):
            raise ValueError('Visible context reference is missing or ambiguous')
        matrix = {'row_ids': context['row_ids'], 'columns': columns,
                  'values': [deepcopy(index[r]) for r in context['row_ids']]}
    elif context.get('format') == ARRAY_FORMAT and set(context) == common | {'columns', 'values'}:
        matrix = {k: deepcopy(context[k]) for k in ['row_ids', 'columns', 'values']}
    else:
        raise ValueError('Unknown compact context format or fields')
    if (not isinstance(matrix['row_ids'], list) or not matrix['row_ids'] or
            any(not isinstance(r, str) for r in matrix['row_ids']) or
            len(matrix['row_ids']) != len(set(matrix['row_ids'])) or
            not isinstance(matrix['columns'], list) or any(not isinstance(c, str) for c in matrix['columns']) or
            len(matrix['columns']) != len(set(matrix['columns'])) or
            not isinstance(matrix['values'], list) or len(matrix['values']) != len(matrix['row_ids']) or
            any(not isinstance(row, list) or len(row) != len(matrix['columns']) for row in matrix['values'])):
        raise ValueError('Malformed compact context coordinate matrix')
    return matrix


def verify_context(sample, declared, evidence, context):
    columns = [c['column'] for c in evidence['columns']]
    if digest(expand_context(context, evidence)) != digest(expected_matrix(sample, declared, columns)):
        raise ValueError('Compact context does not reproduce original source coordinates and values')


def attach_compact(messages, sample, declared):
    """复用原始QA绑定检查，只替换新增的上下文字段，其余载荷逐字段保持。"""
    result = attach_to_qa(messages, sample, declared)
    payload = json.loads(result[1]['content'])
    evidence = payload['evidence']
    matrix = expected_matrix(sample, declared, [c['column'] for c in evidence['columns']])
    rows = evidence.get('rows', [])
    visible = {r['row_id'] for r in rows}
    if len(visible) != len(rows):
        raise ValueError('Duplicate evidence row IDs cannot support a unique reference')
    if all(r in visible for r in matrix['row_ids']):
        context = {'format': REFERENCE_FORMAT, 'row_ids': matrix['row_ids'], 'role': 'header_candidate'}
    else:
        context = {'format': ARRAY_FORMAT, **matrix, 'role': 'header_candidate'}
    verify_context(sample, declared, evidence, context)
    payload['declared_column_context'] = context
    result[1]['content'] = json.dumps(payload, ensure_ascii=False, allow_nan=False)
    return result


def candidate_messages(messages, sample, config=None):
    """与冻结v1相同的检测器和弃权行为，仅改变候选上下文表示。"""
    from .column_context import declaration
    decision = infer_structure(sample, config)
    if decision['status'] == 'abstain':
        return deepcopy(messages), decision
    return attach_compact(messages, sample, declaration(sample, decision['context_rows'])), decision
