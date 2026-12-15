"""独立紧凑声明协议：只改变行域传输编码，复用原角色及断言语义。

先完整解析响应，再按原表行数解码，最后交给原严格解析器。截断输出、
未知行和不确定声明不会被补齐；协议版本及 codec 版本绑定到公共来源。
"""
from copy import deepcopy
import json

from . import role_declarations as expanded
from .contracts import ContractError
from .data import digest
from .row_domain_codec import VERSION as CODEC_VERSION, transform

METHOD='role-condition-compact-ranges-v1'
PARSER='role-condition-compact-ranges-envelope-v1'
INSTRUCTION='''
Transport encoding: return a compact JSON object without indentation or commentary.
For domains.input_rows and domains.output_rows only, use null, original row-ID lists,
or exactly {"ranges":[[start,end],...]} with inclusive integer original row indices.
Example: {"ranges":[[0,9],[12,14]]} means r0 through r9 then r12 through r14.
Preserve original row order and gaps. Never include an unselected row to shorten a range.
No duplicate, overlapping, negative or out-of-table indices. [] is empty; null is unknown.
Use a row-ID list when shorter. All other fields and semantic obligations remain unchanged.
'''


def request(sample):
    """保持原公共输入，显式声明新的 wire 协议及来源绑定。"""
    result=deepcopy(expanded.request(sample))
    result['binding'].update(method=METHOD,codec_version=CODEC_VERSION)
    result['messages'][0]['content']+=INSTRUCTION
    result['messages_hash']=digest(result['messages'])
    return result


def parse(sample,text,binding):
    if binding!=request(sample)['binding']:
        raise ContractError('Compact declaration source/method/codec changed')
    value=transform(expanded.strict_object(text),len(sample['table']['rows']),unpack=True)
    result=expanded.parse(sample,json.dumps(value,ensure_ascii=False,allow_nan=False),
                          expanded.request(sample)['binding'])
    result.update(binding=deepcopy(binding),parser=PARSER)
    return result


def to_contract(sample,declaration):
    """只在验证新绑定后适配原契约；不改变任何条件或执行范围。"""
    if declaration['binding']!=request(sample)['binding'] or declaration.get('parser')!=PARSER:
        raise ContractError('Compact declaration source/method/codec changed')
    adapted=deepcopy(declaration)
    adapted['binding']=expanded.request(sample)['binding']
    return expanded.to_contract(sample,adapted)
