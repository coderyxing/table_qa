"""显式数值格式独立 R2 接口：模型选参数，真实执行器算，原 3B QA 回答。

本模块可用真实后端或明确的 ReplayModel 测试；不自动启动 GPU、不批准
训练链、不改原默认。来源 hash 只绑定公开输入，参考变化不影响模型消息。
"""
from dataclasses import asdict

from .accuracy import ARMS, repair_feedback
from .accuracy_repair import PLAN_RULES, QA_BASE, QA_TASK, transform_plan, qa_messages
from .data import digest
from .inference import public
from .operation_language import FOUR_TYPES_NUMERIC, NUMERIC_VIEW_SYSTEM
from .representation import answer_arm
from .row_abstracts import CallLedger, predict_row_qa

METHOD = 'explicit-numeric-view-r2-v1'
# 只替换与新增显式能力直接冲突的句子；原R2提示常量和旧实验不改。
OLD_NUMERIC_RULE = ('Numeric operations reject units, ranges, scores and footnotes. Use is_number only when the question\n'
                    'truly concerns numeric entries; otherwise retain text evidence. Never guess a numeric conversion.')
NUMERIC_RULE = ('Numeric operations without numeric_view reject units, ranges, scores and footnotes.\n'
                'Only an explicitly declared numeric_view may parse a complete supported unit suffix or #rank.\n'
                'Use is_number only when the question truly concerns numeric entries; otherwise retain evidence.\n'
                'Never guess a unit, numeric conversion or choose a column merely because it parses.')
if PLAN_RULES.count(OLD_NUMERIC_RULE) != 1:
    raise ValueError('Re-audit numeric-view instructions after changing original R2 rules')
PLAN_RULES_NUMERIC = PLAN_RULES.replace(OLD_NUMERIC_RULE, NUMERIC_RULE)


def identity(cfg):
    """拒绝原协议和额外工具混入；完整配置和两阶段提示都进入方法身份。"""
    if (cfg.operation_protocol != FOUR_TYPES_NUMERIC or cfg.mode != 'A4'
            or cfg.max_repairs != 1 or cfg.typed_quantities or cfg.semantic_extract
            or cfg.tool_demonstrations):
        raise ValueError('Explicit numeric-view A4 with one shared repair required')
    return {'method':METHOD, 'operation_protocol':FOUR_TYPES_NUMERIC,
            'settings':asdict(cfg), 'plan_schema_hash':digest(NUMERIC_VIEW_SYSTEM),
            'plan_rules_hash':digest(PLAN_RULES_NUMERIC), 'qa_rules_hash':digest([QA_BASE,QA_TASK]),
            'public_operation_types':4, 'model_summaries':False, 'qa_representations':ARMS,
            'numeric_parser':'explicit-numeric-view-cpu-v1', 'training_approved':False}


def plan_transform(sample, messages):
    """在调用记账前变换，所以保存的消息就是模型实际输入。"""
    result = transform_plan(sample, messages, 'R2')
    if result[0]['content'].count(PLAN_RULES) != 1:
        raise ValueError('Original R2 plan rules missing or duplicated')
    result[0]['content'] = result[0]['content'].replace(PLAN_RULES, PLAN_RULES_NUMERIC)
    return result


def prepare(sample, model, cfg):
    """复用原规划/回滚/反馈循环；不使用人工挑选参数或参考答案。"""
    if sample['dataset'] not in ARMS:
        raise ValueError('Numeric-view prototype supports original three datasets only')
    spec = identity(cfg)
    value = predict_row_qa(sample, model, cfg, preparation_only=True,
                           prompt_transform=plan_transform, feedback_builder=repair_feedback)
    value.update(method=METHOD, method_hash=digest(spec), public_source_hash=digest(public(sample)),
                 training_approved=False, teacher_chain_approved=False)
    return value


def answer(sample, preparation, model, cfg):
    """重放同源已提交操作后复用原QA提示；失败保留、修复名额不重置。"""
    spec = identity(cfg)
    if (sample['dataset'] not in ARMS or preparation.get('method_hash') != digest(spec)
            or preparation.get('operation_protocol') != FOUR_TYPES_NUMERIC
            or preparation.get('public_source_hash') != digest(public(sample))):
        raise ValueError('Numeric-view preparation belongs to another source or method')
    empty = CallLedger(None).metrics; empty['total_seconds'] = 0.0
    value = answer_arm(sample, preparation,
        {'status':'disabled', 'descriptions':[], 'metrics':empty},
        ARMS[sample['dataset']], model, cfg, message_builder=qa_messages,
        feedback_builder=repair_feedback)
    value.update(method=METHOD, method_hash=digest(spec), public_source_hash=digest(public(sample)),
                 operation_protocol=FOUR_TYPES_NUMERIC, training_approved=False,
                 teacher_chain_approved=False)
    return value
