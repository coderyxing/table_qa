"""规划输入的无损重复行编码及字面行线索；不决定统计范围、不删行。"""
from copy import deepcopy
import json

from .column_context import _table
from .component_messages import plan_messages as base_messages, dump, method_spec as base_spec
from .data import digest

VERSION = 'literal-row-patterns-cpu-v1'
LEGEND = '''
Table rows keep original zero-based positions rN. A row object {"repeat":"text"}
means that exact string occurs in EVERY column of that row; it is lossless encoding.
row_patterns lists literal repeated-text, total-label and colon-label row positions,
NOT certified header/subtotal roles. Inspect question scope and source values; do not
automatically drop these rows. Prefer an applicable source subtotal over guessing sums;
never mix a subtotal with its component data rows. Preserve every requested fact.
'''


def method_spec():
    """独立身份绑定基线提示、编码和适用规则，不冒用旧消息方法。"""
    spec={'method':VERSION,'base_method':base_spec(),'legend':LEGEND,
          'row_encoding':'literal-repeat-v1','applicability':'literal patterns or exact repeated string rows',
          'selection_policy':'no automatic row selection'}
    return {**spec,'method_hash':digest(spec)}


def inspect_rows(sample):
    """只检查公开矩阵字面形状；同值行也可能是合法数据，不能硬分角色。"""
    table=_table(sample)
    patterns={'repeat_text':[],'total_label':[],'colon_label':[]}
    for i,row in enumerate(table['rows']):
        if len(row)>1 and all(isinstance(v,str) and v==row[0] for v in row):
            if row[0].strip() and any(c.isalpha() for c in row[0]):patterns['repeat_text'].append(i)
        for value in row[:2]:
            if not isinstance(value,str):continue
            label=value.strip()
            if label.casefold().rstrip(':').strip() in {'total','subtotal','grand total','overall'}:
                if i not in patterns['total_label']:patterns['total_label'].append(i)
            if label.endswith(':') and any(c.isalpha() for c in label):
                if i not in patterns['colon_label']:patterns['colon_label'].append(i)
    return {'version':VERSION,'table_hash':digest(sample['table']),'patterns':patterns,
            'role_semantics_verified':False,'automatic_row_selection':False}


def encode_table(sample):
    """只压缩完全相同的字符串，数字/空值/布尔类型及其他元数据原样保留。"""
    _table(sample)
    table=deepcopy(sample['table'])
    if 'row_encoding' in table:raise ValueError('Original table already declares row_encoding')
    compressed=[];rows=[]
    for i,row in enumerate(table['rows']):
        if len(row)>1 and all(isinstance(v,str) and v==row[0] for v in row):
            rows.append({'repeat':row[0]});compressed.append(i)
        else:rows.append(row)
    table['rows']=rows;table['row_encoding']='literal-repeat-v1'
    return table,compressed


def decode_table(encoded):
    """恢复原矩阵，拒绝含额外字段或非法repeat值的行对象。"""
    table=deepcopy(encoded)
    if table.pop('row_encoding',None)!='literal-repeat-v1':raise ValueError('Unknown row encoding')
    width=len(table['headers']);rows=[]
    for row in table['rows']:
        if isinstance(row,dict):
            if set(row)!={'repeat'} or not isinstance(row['repeat'],str):raise ValueError('Invalid repeated row')
            row=[row['repeat']]*width
        rows.append(row)
    table['rows']=rows;_table({'table':table})
    return table


def plan_messages(sample):
    """独立opt-in提示。原表在执行器中不变，编码/提示只改变模型输入。"""
    messages=base_messages(sample);audit=inspect_rows(sample)
    encoded,compressed=encode_table(sample)
    if digest(decode_table(encoded))!=audit['table_hash']:raise ValueError('Lossless source roundtrip failed')
    audit['compressed_rows']=compressed
    if not compressed and not any(audit['patterns'].values()):
        audit['applicability']='unchanged_no_literal_patterns'
        return messages,audit
    payload=json.loads(messages[1]['content'])
    payload['sample']['table']=encoded
    payload['row_patterns']=audit['patterns']
    messages[0]['content']+=LEGEND
    messages[1]['content']=dump(payload)
    audit['applicability']='lossless_patterns_added'
    return messages,audit
