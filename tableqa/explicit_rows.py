"""原三集的显式行ID选取实验入口；原R2/四章默认配置不变。

只扩展Select_key_rows参数，不新增第五类函数。选择仍由模型完成，
程序验证当前行ID并执行，不能把人工挑行或正确答案包装成模型能力。
"""
from dataclasses import asdict

from .accuracy import ARMS, repair_feedback
from .accuracy_repair import transform_plan, qa_messages, PLAN_RULES, QA_BASE, QA_TASK
from .data import digest
from .operation_language import FOUR_TYPES_ROW_IDS, ROW_ID_SYSTEM
from .representation import answer_arm
from .row_abstracts import predict_row_qa, CallLedger

METHOD = 'explicit-current-row-selection-v1'


def identity(cfg):
    if cfg.operation_protocol != FOUR_TYPES_ROW_IDS:
        raise ValueError('Select the explicit row-ID experimental protocol deliberately')
    return {'method': METHOD, 'operation_protocol': FOUR_TYPES_ROW_IDS, 'settings': asdict(cfg),
            'public_operation_types': 4, 'plan_schema_hash': digest(ROW_ID_SYSTEM),
            'r2_plan_rules_hash': digest(PLAN_RULES), 'qa_prompt_hash': digest([QA_BASE, QA_TASK]),
            'model_summaries': False, 'qa_representations': ARMS}


def prepare(sample, model, cfg):
    if sample['dataset'] not in ARMS:
        raise ValueError('Explicit-row study currently supports only the original three datasets')
    spec = identity(cfg)
    value = predict_row_qa(sample, model, cfg, preparation_only=True,
        prompt_transform=lambda s, messages: transform_plan(s, messages, 'R2'),
        feedback_builder=repair_feedback)
    value.update(method=METHOD, method_hash=digest(spec))
    return value


def answer(sample, preparation, model, cfg):
    if sample['dataset'] not in ARMS or preparation.get('method_hash') != digest(identity(cfg)):
        raise ValueError('Preparation belongs to another dataset/protocol configuration')
    empty = CallLedger(None).metrics;empty['total_seconds'] = 0.0
    value = answer_arm(sample, preparation, {'status': 'disabled', 'descriptions': [], 'metrics': empty},
        ARMS[sample['dataset']], model, cfg, message_builder=qa_messages, feedback_builder=repair_feedback)
    value.update(method=METHOD, method_hash=digest(identity(cfg)), operation_protocol=FOUR_TYPES_ROW_IDS,
                 training_approved=False)
    return value
