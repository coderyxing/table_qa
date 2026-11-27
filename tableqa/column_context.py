"""有明确原坐标声明的列上下文候选；尚未接入默认教师或QA管线。

本模块不识别表头、不猜测首行、不改表状态。调用者必须明确给出作为
列上下文的原始数据行，并绑定完整表的有序内容摘要。校验只能证明值
和坐标真实，不能证明声明的语义角色正确；后续仍需独立冻结识别规则。
只从table读取原值，因此参考答案、标注和公式不参与上下文构造。
"""
from copy import deepcopy
import json
import re

from .data import digest


PROTOCOL = 'declared-column-context-v1'


def _table(sample):
    """严格保留原矩阵；有序摘要避免交换两行后仍错误沿用旧坐标声明。"""
    table = sample['table']
    headers, rows = table['headers'], table['rows']
    if (not isinstance(headers, list) or not headers or
            any(not isinstance(h, str) for h in headers) or not isinstance(rows, list) or
            any(not isinstance(row, list) or len(row) != len(headers) for row in rows)):
        raise ValueError('Column context requires a rectangular original table')
    # 拒绝非JSON/非有限值；不将None、空串、零互相转换。
    json.dumps({'headers': headers, 'rows': rows}, allow_nan=False)
    return {'headers': headers, 'rows': rows}


def declaration(sample, context_rows):
    """显式坐标声明，不等价于自动检测通过或人工审核批准。

    context_rows使用规范表的rN坐标下标，不能传FeTaQA原table_array下标。
    输入顺序就是声明的层级顺序；重复或越界直接拒绝，不偷偷排序或修正。
    """
    table = _table(sample)
    if (not isinstance(context_rows, list) or not context_rows or
            any(type(i) is not int or i < 0 or i >= len(table['rows']) for i in context_rows) or
            len(set(context_rows)) != len(context_rows)):
        raise ValueError('Context rows must be explicit unique in-range integer coordinates')
    return {'protocol': PROTOCOL, 'ordered_table_hash': digest(table), 'context_rows': list(context_rows)}


def build_context(sample, declared, columns):
    """仅输出请求的原始列；被投影删除的其他列及任意监督字段都不进入载荷。

    派生列没有单个原列坐标，当前候选不猜测其上下文。调用者若要处理
    聚合输入含义，须另行设计和验证来源映射，而不能把别名伪装成cN。
    """
    table = _table(sample)
    if (not isinstance(declared, dict) or
            set(declared) != {'protocol', 'ordered_table_hash', 'context_rows'}):
        raise ValueError('Unexpected column-context declaration fields')
    expected = declaration(sample, declared['context_rows'])
    if declared != expected:
        raise ValueError('Column-context declaration is not bound to this ordered table')
    if (not isinstance(columns, list) or
            any(not isinstance(c, str) or not re.fullmatch(r'c(?:0|[1-9][0-9]*)', c) or
                int(c[1:]) >= len(table['headers']) for c in columns) or
            len(columns) != len(set(columns))):
        raise ValueError('Context columns must be unique original column IDs')
    result = {'protocol': PROTOCOL, 'declaration_hash': digest(expected),
              'ordered_table_hash': expected['ordered_table_hash'],
              'role_validation': 'declared_coordinates_only_not_automatic_header_detection', 'columns': []}
    for c in columns:
        i = int(c[1:])
        result['columns'].append({'column': c, 'parent_header': table['headers'][i],
                                  'source_cells': [{'cell_id': f'r{r}:{c}', 'row_id': f'r{r}',
                                                    'value': deepcopy(table['rows'][r][i])}
                                                   for r in expected['context_rows']]})
    return result


def verify_context(sample, declared, columns, context):
    """逐字段重建比对；值篡改、额外字段、漏列和错行都不能静默通过。"""
    if digest(context) != digest(build_context(sample, declared, columns)):
        raise ValueError('Column context differs from its declared source coordinates')


def attach_to_qa(messages, sample, declared):
    """显式候选消息构造器：只支持原始列的table证据，保留旧QA载荷逐字段值。

    不改共享public()、提示常量、训练记录或推理默认值。暂不支持文本
    证据、聚合列或重复附加；这些边界显式拒绝，避免表面上“支持所有情况”。
    原表头上下文中的文字仍然是数据，不能作为新系统指令。
    """
    if (not isinstance(messages, list) or len(messages) != 2 or
            messages[0].get('role') != 'system' or messages[1].get('role') != 'user'):
        raise ValueError('Expected the initial two-message QA prompt')
    payload = json.loads(messages[1]['content'])
    if (payload.get('phase') != 'qa' or 'declared_column_context' in payload or
            payload.get('question') != sample['question'] or payload.get('task') != sample['task']):
        raise ValueError('Expected an unmodified QA payload')
    evidence = payload.get('evidence', {})
    if evidence.get('format') != 'table' or not isinstance(evidence.get('columns'), list):
        raise ValueError('Candidate currently requires table evidence with explicit columns')
    columns = [c['column'] for c in evidence['columns']]
    context = build_context(sample, declared, columns)
    table = _table(sample)
    for row in evidence.get('rows', []):
        rid = row.get('row_id')
        if (not isinstance(rid, str) or not re.fullmatch(r'r(?:0|[1-9][0-9]*)', rid) or
                int(rid[1:]) >= len(table['rows'])):
            raise ValueError('Candidate requires original row coordinates, not aggregate rows')
        expected = [table['rows'][int(rid[1:])][int(c[1:])] for c in columns]
        if digest(row.get('values')) != digest(expected):
            raise ValueError('QA evidence is not bound to the original table values')
    result = deepcopy(messages)
    payload['declared_column_context'] = context
    result[1]['content'] = json.dumps(payload, ensure_ascii=False, allow_nan=False)
    return result
