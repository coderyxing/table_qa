"""独立恢复R2消息接口；旧分量/行结构候选留作冻结实验复现，不混用。"""
import json

from .accuracy_repair import transform_plan
from .component_chain import run_component_chain
from .core import TableState
from .data import digest
from .inference import public,context
from .operation_language import FOUR_TYPES,decode_operations
from .representation import evidence_messages
from .row_abstracts import source_rows
from .r2_legacy_prompts import TEACHER_SYSTEM,PLAN_INSTRUCTION,QA_SYSTEM

METHOD='r2-recorded-messages-cpu-v1'


def method_spec():
    """承诺消息兼容，不冒充旧执行库或已证明的新模型效果。"""
    value={'method':METHOD,'teacher_system':digest(TEACHER_SYSTEM),'plan_instruction':digest(PLAN_INSTRUCTION),
           'qa_system':digest(QA_SYSTEM),'input':'explicit IDs and lossless R2 arrays',
           'execution':'current CPU four-type chain; not frozen8a identity','component_extension':False}
    return {**value,'method_hash':digest(value)}


def plan_messages(sample):
    """显式列/行ID与完整矩阵；原样使用历史系统提示及指令。"""
    if sample.get('dataset')!='fetaqa' or sample.get('task')!='freeform':
        raise ValueError('This restored message asset is FeTaQA freeform only')
    state=TableState.from_table(sample['table'])
    payload=context(public(sample),state,[],mode='A4',operation_protocol=FOUR_TYPES)
    # 复用既有无损数组函数；R2系统文本使用已核对的历史资产，不继承新schema变动。
    result=transform_plan(sample,[{'role':'system','content':''},{'role':'user','content':payload}],'R1')
    value=json.loads(result[1]['content']);value['instruction']=PLAN_INSTRUCTION
    result[0]['content']=TEACHER_SYSTEM
    result[1]['content']=json.dumps(value,ensure_ascii=False)
    return result


def checked_operations(operations):
    """不向未声明扩展的R2控制组偷偷开放component参数。"""
    return decode_operations(operations,FOUR_TYPES)


def qa_messages(sample,operations):
    """重放原表后使用单一freeform QA资产，无摘要或三任务混合示例。"""
    if sample.get('dataset')!='fetaqa' or sample.get('task')!='freeform':
        raise ValueError('This restored QA asset is FeTaQA freeform only')
    atomic=checked_operations(operations)
    state,trace=run_component_chain(TableState.from_table(sample['table']),operations)
    rows=source_rows(public(sample),state,atomic)
    result=evidence_messages(public(sample),rows,'table')
    result[0]['content']=QA_SYSTEM
    return result,trace
