"""相邻行选择的独立R2实验入口；默认方法与历史实验保持不变。

公开操作仍为四类。模型选择锚点及偏移参数，执行器完成当前域选择，
QA继续读取原R2表示，不生成模型摘要或恢复已删除数据。
"""
from dataclasses import asdict

from .accuracy import ARMS, repair_feedback
from .accuracy_repair import transform_plan, qa_messages, PLAN_RULES, QA_BASE, QA_TASK
from .data import digest
from .operation_language import FOUR_TYPES_RELATIVE, RELATIVE_ROW_SYSTEM
from .representation import answer_arm
from .row_abstracts import predict_row_qa, CallLedger

METHOD = 'relative-current-row-selection-v1'


def identity(cfg):
    """协议和提示共同绑定方法，不允许混用旧链或自动切换默认。"""
    if cfg.operation_protocol != FOUR_TYPES_RELATIVE:
        raise ValueError('Select the relative-row experimental protocol deliberately')
    return {'method': METHOD, 'operation_protocol': FOUR_TYPES_RELATIVE,
            'settings': asdict(cfg), 'public_operation_types': 4,
            'plan_schema_hash': digest(RELATIVE_ROW_SYSTEM),
            'r2_plan_rules_hash': digest(PLAN_RULES),
            'qa_prompt_hash': digest([QA_BASE, QA_TASK]),
            'model_summaries': False, 'qa_representations': ARMS}


def prepare(sample, model, cfg):
    """复用真实规划、程序执行、回滚和全题共享修复预算。"""
    if sample['dataset'] not in ARMS:
        raise ValueError('Relative-row prototype supports the original three datasets only')
    spec = identity(cfg)
    result = predict_row_qa(sample, model, cfg, preparation_only=True,
        prompt_transform=lambda s, messages: transform_plan(s, messages, 'R2'),
        feedback_builder=repair_feedback)
    result.update(method=METHOD, method_hash=digest(spec), training_approved=False)
    return result


def answer(sample, preparation, model, cfg):
    """QA提示不因相邻模式改变；失败与剩余预算继续由原入口处理。"""
    if sample['dataset'] not in ARMS or preparation.get('method_hash') != digest(identity(cfg)):
        raise ValueError('Preparation belongs to another relative-row configuration')
    empty = CallLedger(None).metrics
    empty['total_seconds'] = 0.0
    result = answer_arm(sample, preparation,
        {'status': 'disabled', 'descriptions': [], 'metrics': empty},
        ARMS[sample['dataset']], model, cfg,
        message_builder=qa_messages, feedback_builder=repair_feedback)
    result.update(method=METHOD, method_hash=digest(identity(cfg)),
                  operation_protocol=FOUR_TYPES_RELATIVE, training_approved=False,
                  teacher_chain_approved=False)
    return result
