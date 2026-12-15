"""独立显式schema接口；仅显式协议接入完整管线，不改旧方法或分数。"""
from copy import deepcopy
import json

from . import role_scope_declarations as original
from .contracts import ContractError
from .data import digest

METHOD='role-program-scope-explicit-schema-cpu-v1'
PIPELINE_METHOD='role-program-scope-explicit-schema-pipeline-v1'
# 纯合成语法例；没有参考答案或断言真假标签。
EXAMPLE={'conditions':[
    {'id':'person','quote':'Dara','role':'selection','after':[],'input_from':'source',
     'operation':{'op':'Select_key_rows','mode':'filter','column':'c0','cmp':'eq','value':'Dara'}},
    {'id':'round','quote':'before round 6','role':'assertion','after':['person'],'input_from':'person',
     'assertion':{'kind':'cell','column':'c1','cmp':'lt','value':6,'type':'number'}}],
    'unresolved':False,'issues':[]}
INSTRUCTION=original.INSTRUCTION+'''
Required object fields for EVERY condition: id, quote, role, after, input_from.
after is ALWAYS an array of condition IDs, including [] when there are no prerequisites.
selection/statistic additionally requires operation:{...}; assertion instead requires assertion:{...}.
Do not put operation fields beside operation. Do not put input_from inside operation.
input_from names the input state; after names prerequisites. Neither replaces the other.
Synthetic syntax example ONLY: headers Name,Round; rows [Dara,8],[Mira,2];
statement "Dara was selected before round 6.". Choose current question fields and values:
'''+json.dumps(EXAMPLE,ensure_ascii=False,separators=(',',':'))


def request(sample):
    value=deepcopy(original.request(sample))
    value['binding'].update(method=METHOD,base_method=original.METHOD)
    value['messages'][0]['content']=INSTRUCTION
    value['messages_hash']=digest(value['messages'])
    return value


def parse(sample,text,binding):
    """不补after、不推断依赖；显式转换到旧编译器并保留新提示身份。"""
    if binding!=request(sample)['binding']:raise ContractError('Explicit schema prompt/source changed')
    declaration=original.parse(sample,text,original.request(sample)['binding'])
    declaration['schema_prompt']={'binding':deepcopy(binding),'messages_hash':request(sample)['messages_hash']}
    return declaration


def _base(sample,declaration):
    value=deepcopy(declaration);prompt=value.pop('schema_prompt',None);req=request(sample)
    if prompt!={'binding':req['binding'],'messages_hash':req['messages_hash']}:
        raise ContractError('Explicit schema prompt binding changed')
    # 原验证器继续重编译全部范围，不允许新增提示身份绕过语义检查。
    original.to_contract(sample,value)
    return value


def to_contract(sample,declaration):return original.to_contract(sample,_base(sample,declaration))
def prepare(sample,state,operations,declaration):return original.prepare(sample,state,operations,_base(sample,declaration))
def verify(sample,prepared,label,contract,declaration):return original.verify(sample,prepared,label,contract,_base(sample,declaration))
