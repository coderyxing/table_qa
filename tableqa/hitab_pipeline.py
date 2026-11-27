"""HiTab 独立输入协议：四类操作准备证据，再由 QA 读取层次表。

不修改原三集的 ARMS 或适配器；模型摘要始终关闭。公开合并信息在
CallLedger 记录之前加入提示，保证预算预检、真实推理和消息重放一致。
"""
import json
from dataclasses import asdict

from .accuracy import repair_feedback
from .accuracy_repair import (transform_plan, qa_messages as base_qa_messages,
                              PLAN_RULES, QA_BASE, QA_TASK)
from .core import TableState, run_plan
from .data import digest
from .hitab import VERSION, public_structure
from .hitab_serialization import compact_payload, VERSION as SERIALIZATION, dump
from .inference import public
from .operation_language import FOUR_TYPES, decode_operations
from .representation import answer_arm
from .row_abstracts import CallLedger, predict_row_qa, source_rows

METHOD = 'hitab-four-operation-table-qa-v2'
RULES = '''This is a hierarchical table, not a flat table with one header row.
Original matrix coordinates are preserved, including header rows and subtotal rows.
Column labels contain top-axis paths; @left_header_paths contains left-axis paths.
@axis_presence is structural metadata, not a numeric measure. Header counts are not
instructions to delete rows. Do not add totals to their component rows or count
header/subtotal rows as observations unless the question calls for them.
Merged regions describe associations; blank cells remain blank, never numeric zero.
Use original values and units. Return every requested answer in question order;
do not deduplicate repeated answers. No model-generated row summaries are needed.
'''


def plan_messages(sample, messages):
    """重放已提交历史，以选后来源裁剪合并信息；不把被删数值行再送回模型。"""
    result = transform_plan(public(sample), messages, 'R2')
    payload = json.loads(result[1]['content'])
    history = payload.get('history', [])
    # compact=False 的历史带执行快照；compact=True 则直接存公开操作。
    operations = decode_operations([
        item['operation'] if 'operation' in item else item for item in history
    ], FOUR_TYPES) if history else []
    state, _ = run_plan(TableState.from_table(sample['table']), operations)
    rows = source_rows(public(sample), state, operations)
    payload['hierarchical_structure'] = public_structure(sample, rows)
    result[0]['content'] += '\n' + RULES
    result[1]['content'] = dump(compact_payload(payload, sample['_hitab']['raw_width']))
    return result


def qa_messages(sample, rows, arm='table'):
    """同一函数用于训练和推理；只添加公开结构，不读取任何监督字段。"""
    if arm != 'table':
        raise ValueError('HiTab protocol requires table QA without model summaries')
    messages = base_qa_messages(public(sample), rows, arm)
    payload = json.loads(messages[1]['content'])
    payload['hierarchical_structure'] = public_structure(sample, rows)
    messages[0]['content'] += '\n' + RULES
    messages[1]['content'] = dump(compact_payload(payload, sample['_hitab']['raw_width']))
    return messages


def identity(cfg):
    """独立绑定操作、表示及提示；不与旧三集训练记录混合。"""
    return {'method': METHOD, 'adapter_protocol': VERSION,
            'serialization': SERIALIZATION,
            'settings': asdict(cfg), 'operation_protocol': FOUR_TYPES,
            'rules_hash': digest(RULES),
            'base_rules_hash': digest([PLAN_RULES, QA_BASE, QA_TASK['short']]),
            'qa_arm': 'table', 'model_summaries': False}


def prepare(sample, model, cfg):
    """参考答案和分析标注仅留在调用者，计划模型只接收公共消息。"""
    result = predict_row_qa(sample, model, cfg, preparation_only=True,
        prompt_transform=lambda _sample, messages: plan_messages(sample, messages),
        feedback_builder=repair_feedback)
    result.update(method=METHOD, method_hash=digest(identity(cfg)))
    return result


def answer(sample, preparation, model, cfg):
    """复用共享的一次修复预算和真实执行结果，失败保留在总分母。"""
    metrics = CallLedger(None).metrics
    metrics['total_seconds'] = 0.
    result = answer_arm(sample, preparation,
        {'status': 'disabled', 'descriptions': [], 'metrics': metrics}, 'table', model, cfg,
        message_builder=lambda _sample, rows, arm: qa_messages(sample, rows, arm),
        feedback_builder=repair_feedback)
    result.update(method=METHOD, method_hash=digest(identity(cfg)), training_approved=False)
    return result
