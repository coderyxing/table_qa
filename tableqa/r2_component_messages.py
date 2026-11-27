"""CPU候选：完整R2接口加显式分量参数，不改变已冻结的R2控制组。

模型仍只选择四类操作及参数。分量计算复用严格执行器，QA只读取计算
结果与来源声明；标签和可执行性均不代表题意范围或分量含义已获审核。
"""
from .component_chain import METHOD as CHAIN_METHOD
from .component_messages import RULES, qa_messages as component_qa
from .data import digest
from .r2_messages import (
    method_spec as r2_spec,
    plan_messages as r2_plan,
    qa_messages as r2_qa,
)
from .r2_legacy_prompts import QA_SYSTEM

METHOD = 'r2-explicit-component-messages-cpu-v1'
EXTENSION = '''
Declared extension to the four existing operation types only:
For Groupby_or_sortby_column mode=groupby, an aggregation may explicitly supply
component as documented below. This is not a new operation type and does not
authorize guessing conversions. Choose the literal delimiter and tuple arity
from the source cells; every selected cell must match the declared shape.
Use an existing correct subtotal when possible. If the declared shape does not
fit the selected rows, retain original evidence rather than invent a total.
'''+RULES


def method_spec():
    """新身份绑定完整R2及附加协议，不能冒用此前候选或控制组记录。"""
    value = {
        'method': METHOD,
        'r2': r2_spec(),
        'chain_method': CHAIN_METHOD,
        'plan_extension': digest(EXTENSION),
        'qa_system': digest(QA_SYSTEM),
        'noncomponent_qa': 'exact restored R2 messages',
        'component_qa': 'strict executed table plus computation declarations',
        'public_operation_types': 4,
    }
    return {**value, 'method_hash': digest(value)}


def plan_messages(sample):
    """保留R2的完整状态和规则，仅追加明确声明的参数扩展。"""
    messages = r2_plan(sample)
    messages[0]['content'] += EXTENSION
    return messages


def qa_messages(sample, operations):
    """从原表重放，不接受外部提供的总计或参考答案。

    不含扩展参数时直接走R2构造器，防止再次退化为通用三任务提示。
    含参数时由严格执行器校验全部来源值，QA保留同一FeTaQA系统提示。
    """
    # 即使走扩展路径，也先检查R2资产限定的数据集/任务与公开输入。
    r2_plan(sample)
    extended = isinstance(operations, list) and any(
        isinstance(op, dict) and isinstance(op.get('aggregations'), list)
        and any(isinstance(a, dict) and 'component' in a for a in op['aggregations'])
        for op in operations
    )
    if not extended:
        return r2_qa(sample, operations)
    messages, trace = component_qa(sample, operations)
    messages[0]['content'] = QA_SYSTEM
    return messages, trace
