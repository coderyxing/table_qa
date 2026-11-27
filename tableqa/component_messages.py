"""独立候选的规划/QA公共提示；训练与推理须复用同一构造器。"""
from copy import deepcopy
import json

from .component_chain import METHOD as CHAIN_METHOD, run_component_chain
from .core import TableState
from .data import digest, section_context
from .inference import public
from .operation_language import ROW_SYSTEM
from .representation import QA_SYSTEM

METHOD = 'explicit-component-messages-cpu-v2'
# 旧ROW_SYSTEM的行描述阶段不适用于本候选的直接表格QA，不能误导规划模型。
_OLD_HANDOFF = ('This finishes table preparation and requests textual descriptions for EVERY retained row and column.\n'
                'It does NOT contain an answer, assertion, value, or generated text. A separate row-description stage follows execution.')
if ROW_SYSTEM.count(_OLD_HANDOFF) != 1:
    raise ValueError('Recheck candidate handoff after changing the legacy row protocol')
BASE_SYSTEM = ROW_SYSTEM.replace(_OLD_HANDOFF,
    'This hands ALL retained cells directly to QA; no row descriptions or answers in the plan.')
RULES = '''
Optional groupby aggregate component:
{"fn":"sum","column":"c1","as":"wins","component":{"delimiter":"–","parts":2,"index":0,"label":"wins"}}.
parts=2|3; index is zero-based; literal delimiter=-|–|−|:.
Unsigned integers; no missing parts/signs/suffixes. sum/mean/min/max only.
Resolve meaning/domain; shape/labels cannot certify semantics. Exclude duplicate subtotals.
Preserve every question part; unsuitable conversion keeps original rows. Max 8 steps.
No required execution-feedback.
repair_feedback requests corrected complete JSON; step is zero-based.
'''


def dump(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))


def method_spec():
    """提示内容和执行候选绑定独立身份，不冒用旧four-types-v2方法。"""
    spec = {'method':METHOD,'chain_method':CHAIN_METHOD,'plan_prompt':BASE_SYSTEM+RULES,
            'qa_prompt':QA_SYSTEM,'representation':'table-plus-computation-declarations-v1'}
    return {**spec,'method_hash':digest(spec)}


def plan_messages(sample):
    """只传白名单公开样本；同一函数供未来训练/推理调用，不复制提示。"""
    visible=public(sample)
    # 来源身份及协议版本由审计记录绑定，不占模型题面预算。
    visible.pop('id',None)
    visible.pop('dataset',None)
    return [{'role':'system','content':BASE_SYSTEM+RULES},
            {'role':'user','content':dump({'phase':'plan','sample':visible})}]


def qa_messages(sample, operations, *, component_schema='v1', include_source_context=False):
    """从原表重放后构造QA，拒绝调用方伪造的中间状态或来源缓存。

    完整字符审计留在trace；模型输入包含结果、明确的计算参数与输入行ID。
    声明是数据而不是语义审核结论，不引入参考/高亮/预期答案。
    """
    visible=public(sample)
    state,trace=run_component_chain(TableState.from_table(visible['table']),operations,component_schema=component_schema)
    headers={f'c{i}':h for i,h in enumerate(visible['table']['headers'])}
    computations=[]
    for i,step in enumerate(trace):
        op=step['operation']
        if op.get('op')=='Groupby_or_sortby_column' and op.get('mode')=='groupby':
            previous=dict(headers)
            headers={c:previous[c] for c in op.get('by',[])}
            for aggregate in op['aggregations']:
                source_header=previous.get(aggregate.get('column'),'rows')
                declaration={'step':i,'output_column':aggregate['as'],'fn':aggregate['fn'],
                             'source_column':aggregate.get('column'),'source_header':source_header,
                             'input_row_ids':step['before']['row_ids']}
                if 'component' in aggregate:
                    declaration['component']=deepcopy(aggregate['component'])
                    declaration['semantic_correctness']='not_proven'
                    if component_schema in ('mixed-v1','mixed-v2'):
                        declaration['declared_missing_component_rows']=[
                            entry['row_id'] for entry in step['component_audit']['extractions']
                            if entry['output_column']==aggregate['as']
                            and entry.get('value_origin')=='declared_missing_component']
                    argument=f"{source_header}; declared component {dump(aggregate['component'])}"
                else:
                    argument=source_header
                headers[aggregate['as']]=f"{aggregate['as']} = {aggregate['fn']}({argument})"
                computations.append(declaration)
    payload={'phase':'qa','task':visible['task'],'question':visible['question'],
             'table_title':visible.get('title',''),'empty_result':not state.rows,
             'evidence':{'format':'table','columns':[{'column':c,'header':headers[c]} for c in state.columns],
                         'rows':[{'row_id':rid,'values':[row[c] for c in state.columns]}
                                 for rid,row in zip(state.row_ids,state.rows)]},
             'computations':computations, 'range_correctness':'not_proven', **section_context(visible)}
    if include_source_context:
        from .component_context import contributing_rows
        payload['source_context']=contributing_rows(visible,state)
    return [{'role':'system','content':QA_SYSTEM},{'role':'user','content':dump(payload)}],trace
