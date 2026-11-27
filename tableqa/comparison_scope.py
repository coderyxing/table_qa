"""训练侧比较范围候选：不改四类操作、执行器、QA或默认配置。

原训练轨迹存在先删除比较对象再求极值、把两个独立查询写成连续AND
等语义错误。本候选仅教教师保留比较总体；不把空结果自动判错，
不按参考答案修复，不增加调用次数。必须独立试采，不能冒充已提分。
"""
from dataclasses import asdict

from .accuracy import ARMS, repair_feedback
from .accuracy_repair import transform_plan, qa_messages, PLAN_RULES, QA_BASE, QA_TASK
from .data import digest
from .operation_language import FOUR_TYPES, ROW_SYSTEM
from .representation import answer_arm
from .row_abstracts import predict_row_qa, CallLedger

METHOD = 'comparison-scope-preservation-v1'
RULES = '''
Before filtering, identify the comparison population. Synthetic City/Count table: A/7, B/9.
For "A is smallest of all", extreme Count(min) on ALL rows; retain City for QA. Never filter
City=A before a global extreme. For "A vs B", retain BOTH with one in filter; successive
eq filters are AND, not two lookups. Keep every operand and any denominator or sequence
needed by the question. Retain full evidence when uncertain. Do not replace a requested
condition with an unrelated cell value. These examples are synthetic, not source facts.
'''


def identity(cfg):
    """独立方法身份完整绑定原R2提示及新规则，不修改历史方法hash。"""
    if cfg.operation_protocol != FOUR_TYPES:
        raise ValueError('Scope study requires the original four-types-v2 protocol')
    return {'method': METHOD, 'settings': asdict(cfg), 'operation_protocol': FOUR_TYPES,
            'rules_hash': digest(RULES), 'r2_rules_hash': digest(PLAN_RULES),
            'schema_hash': digest(ROW_SYSTEM), 'qa_hash': digest([QA_BASE, QA_TASK]),
            'model_summaries': False}


def transform(sample, messages):
    """仅追加固定合成教学；不读取答案、标注、题号或历史分数。"""
    result = transform_plan(sample, messages, 'R2')
    result[0]['content'] += '\n' + RULES
    return result


def prepare(sample, model, cfg):
    if sample['dataset'] not in {'wikitq', 'tabfact'}:
        raise ValueError('Scope pilot supports only WikiTQ and TabFact')
    spec = identity(cfg)
    result = predict_row_qa(sample, model, cfg, preparation_only=True,
                            prompt_transform=transform, feedback_builder=repair_feedback)
    result.update(method=METHOD, method_hash=digest(spec))
    return result


def answer(sample, preparation, model, cfg):
    if sample['dataset'] not in {'wikitq', 'tabfact'} or preparation.get('method_hash') != digest(identity(cfg)):
        raise ValueError('Scope preparation identity differs')
    empty = CallLedger(None).metrics
    empty['total_seconds'] = 0.0
    result = answer_arm(sample, preparation, {'status': 'disabled', 'descriptions': [], 'metrics': empty},
                        ARMS[sample['dataset']], model, cfg, message_builder=qa_messages,
                        feedback_builder=repair_feedback)
    result.update(method=METHOD, method_hash=digest(identity(cfg)), training_approved=False)
    return result
