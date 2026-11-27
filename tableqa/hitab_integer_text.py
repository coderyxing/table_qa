"""用按行类型位图压缩原矩阵中的规范整数字符串，保留其原始字符串类型。

这是CPU探索原型，元数据开销较大，未接入当前教师或QA管线。
仅作用于公开载荷的二维原始列，不解析单位、逗号、百分比、小数、
前导零或负零。空值、空串、布尔、原数值均不变；编码立即精确反解。
"""
from copy import deepcopy
import re

from .hitab_serialization import dump

VERSION='hitab-canonical-integer-strings-v1'
LEGEND=('Rows contain displayed integers for canonical integer strings. For each row, '
        'a set bit i in the corresponding mask means value i originally had string type; '
        'restore it with its exact decimal text. All other types and values are unchanged.')


def _tables(payload):
    if 'state' in payload:
        state=payload['state'];yield 'state',state['columns'],state['rows']
    if isinstance(payload.get('evidence'),dict):
        e=payload['evidence'];yield 'evidence',[c['column'] for c in e['columns']],[r['values'] for r in e['rows']]


def restore(payload,width):
    result=deepcopy(payload);encoding=result.pop('integer_text_encoding')
    if encoding.get('version')!=VERSION or encoding.get('legend')!=LEGEND:
        raise ValueError('Unknown integer-text encoding')
    masks=encoding['masks'];used=set()
    for name,columns,rows in _tables(result):
        used.add(name)
        if len(masks[name])!=len(rows):raise ValueError('Integer mask row alignment differs')
        for mask,row in zip(masks[name],rows):
            if type(mask) is not int or mask<0 or mask>>len(columns):
                raise ValueError('Invalid integer-string type mask')
            for i,c in enumerate(columns):
                if mask & (1<<i):
                    if not re.fullmatch(r'c\d+',c) or int(c[1:])>=width or type(row[i]) is not int:
                        raise ValueError('Mask targets a non-original integer cell')
                    row[i]=str(row[i])
    if set(masks)!=used:raise ValueError('Unknown table in integer-string masks')
    return result


def compact(payload,width):
    result=deepcopy(payload);masks={}
    for name,columns,rows in _tables(result):
        masks[name]=[]
        for row in rows:
            mask=0
            for i,c in enumerate(columns):
                value=row[i]
                if (re.fullmatch(r'c\d+',c) and int(c[1:])<width and isinstance(value,str)
                    and len(value)<=100 and re.fullmatch(r'-?(?:0|[1-9][0-9]*)',value)
                    and str(int(value))==value):
                    row[i]=int(value);mask|=1<<i
            masks[name].append(mask)
    result['integer_text_encoding']={'version':VERSION,'legend':LEGEND,'masks':masks}
    if dump(restore(result,width))!=dump(payload):
        raise ValueError('Integer-text compression changed original value or type')
    return result
