"""固定计划的原表证据对照；不自动改计划，不是默认原表回退。

用于检验单调删行后丢失比较对象是否限制QA。新增的原表是完整公开
数据，明确区分于执行结果；不把原表所有行称为查询命中，不使用标注
或参考答案决定路径。上游失败继续失败，不能靠该视图掩盖执行失败。
"""
from dataclasses import asdict
import json

from .accuracy import ARMS, repair_feedback
from .accuracy_repair import qa_messages as base_messages, QA_BASE, QA_TASK
from .data import digest
from .inference import public
from .operation_language import FOUR_TYPES
from .representation import answer_arm
from .row_abstracts import CallLedger

METHOD = 'fixed-plan-full-source-context-v1'
CONTRACT = '''
original_table is the complete source table, while evidence is the executed plan result.
Use the original table to check missing comparison operands or an insufficient result.
Original rows are NOT automatically query matches. Resolve the question's actual scope.
'''


def identity(cfg):
    if cfg.operation_protocol != FOUR_TYPES:
        raise ValueError('Source-context study requires original four-types-v2')
    return {'method': METHOD, 'settings': asdict(cfg), 'qa_hash': digest([QA_BASE, QA_TASK]),
            'context_contract_hash': digest(CONTRACT), 'original_table_format': 'all-rows-column-id-arrays-v1',
            'model_summaries': False, 'upstream_failure_fallback': False}


def messages(sample, rows, arm):
    """只读公开源矩阵；保留重复表头、原值类型、空值及稳定坐标。"""
    source = public(sample)
    result = base_messages(source, rows, arm)
    result[0]['content'] += CONTRACT
    payload = json.loads(result[1]['content'])
    table = source['table']
    payload['original_table'] = {
        'columns': [{'column': f'c{i}', 'header': h} for i, h in enumerate(table['headers'])],
        'row_ids': [f'r{i}' for i in range(len(table['rows']))],
        'rows': table['rows'], 'scope': 'complete original source; not filtered query matches'}
    result[1]['content'] = json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
    return result


def answer(sample, preparation, model, cfg):
    if sample['dataset'] not in {'wikitq', 'tabfact'}:
        raise ValueError('Initial source-context study supports only WikiTQ/TabFact')
    spec = identity(cfg)
    empty = CallLedger(None).metrics
    empty['total_seconds'] = 0.0
    value = answer_arm(sample, preparation, {'status': 'disabled', 'descriptions': [], 'metrics': empty},
                       ARMS[sample['dataset']], model, cfg, message_builder=messages,
                       feedback_builder=repair_feedback)
    value.update(method=METHOD, method_hash=digest(spec), training_approved=False)
    return value
