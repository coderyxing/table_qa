"""待批准的FeTaQA固定计划QA候选；不主动加载模型、训练或修改默认管线。

检测规则固定来自训练侧CPU验收。可用原坐标的表格证据才加列上下文；
聚合/派生或空列状态明确标记不适用并保持原输入。这不是根据参考或
模型答案选路，也不是失败后回退。格式或来源损坏仍报错，不静默吞掉。
"""
import re
import json
from copy import deepcopy

from .accuracy import repair_feedback
from .accuracy_repair import qa_messages
from .column_context import declaration
from .compact_column_context import attach_compact
from .header_structure import DEFAULT_CONFIG, infer_structure
from .representation import answer_arm
from .row_abstracts import CallLedger


METHOD = 'fetaqa-fixed-r2-header-context-qa-v1'


def transform_messages(sample, messages):
    """预声明能力边界；不检查题目答案、参考、分数或人工标签。"""
    decision = infer_structure(sample, DEFAULT_CONFIG)
    info = {'decision': decision, 'context_added': False, 'applicability': None}
    if decision['status'] == 'abstain':
        info['applicability'] = 'structure_abstained'
        return deepcopy(messages), info
    payload = json.loads(messages[1]['content'])
    evidence = payload['evidence']
    if evidence.get('format') != 'table':
        info['applicability'] = 'not_applicable_non_table_evidence'
        return deepcopy(messages), info
    columns = [c['column'] for c in evidence['columns']]
    if not columns:
        info['applicability'] = 'not_applicable_empty_columns'
        return deepcopy(messages), info
    if (any(not isinstance(c, str) or not re.fullmatch(r'c(?:0|[1-9][0-9]*)', c) for c in columns) or
            any(not isinstance(r['row_id'], str) or not re.fullmatch(r'r(?:0|[1-9][0-9]*)', r['row_id'])
                for r in evidence.get('rows', []))):
        info['applicability'] = 'not_applicable_aggregate_or_derived_coordinates'
        return deepcopy(messages), info
    result = attach_compact(messages, sample, declaration(sample, decision['context_rows']))
    info.update(context_added=True, applicability='original_coordinate_context_added')
    return result, info


def message_builder(sample, rows, arm):
    """沿用原R2任务提示，仅附加冻结列上下文，不加入章节标题等其他改动。"""
    return transform_messages(sample, qa_messages(sample, rows, arm))[0]


def answer(sample, preparation, model, settings, method_hash):
    """运行入口由外层控制；全题修复预算继续扣除教师已用次数。

    此函数不会创建后端或更换权重；新教师、摘要、训练和默认回退均不在
    本候选内。上游准备失败仍由原answer_arm保留到总分母。
    """
    empty = CallLedger(None).metrics
    empty['total_seconds'] = 0.
    result = answer_arm(sample, preparation, {'status': 'disabled', 'descriptions': [], 'metrics': empty},
                        'table', model, settings, message_builder=message_builder, feedback_builder=repair_feedback)
    result.update(method=METHOD, method_hash=method_hash, training_approved=False)
    return result
