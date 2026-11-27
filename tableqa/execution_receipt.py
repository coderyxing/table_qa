"""独立CPU视图：把实际执行范围交给QA，不替模型认证题意或判断标签。"""
from copy import deepcopy
import json

from .accuracy_repair import qa_messages as original_qa
from .core import TableState, run_plan, reads
from .data import digest
from .inference import public
from .operation_language import FOUR_TYPES, raise_operation
from .row_abstracts import source_rows

METHOD = 'executed-scope-receipt-cpu-v1'


def method_spec():
    value = {'method': METHOD, 'public_operations': FOUR_TYPES,
             'source': 'replay actual atomic plan from public original table',
             'scope': 'row counts and global/subset/derived execution domains',
             'question_semantics_verified': False, 'automatic_answer': False,
             'qa_system_changed': False, 'datasets': ['wikitq', 'tabfact']}
    return {**value, 'method_hash': digest(value)}


def replay_receipt(sample, preparation):
    """返回执行收据及状态；拒绝篡改过的旧trace，不信任来源缓存。

    full_original_row_domain只说明算子的输入是否仍包含原始全部行。
    对派生分组保留None，不能把分组行数当原表行数。比较结果也不
    证明它就是问题要求的比较列、时间类型或候选范围。
    """
    if preparation.get('status') != 'prepared':
        raise ValueError('Execution receipt requires a completed preparation')
    if (preparation.get('id'), preparation.get('dataset')) != (sample['id'], sample['dataset']):
        raise ValueError('Receipt source identity differs')
    visible = public(sample)
    state, trace = run_plan(TableState.from_table(visible['table']), preparation['operations'])
    if not state.abstracts_ready or state.answered:
        raise ValueError('Receipt requires a completed evidence boundary without an answer')
    if trace != preparation['trace'] or sorted(state.evidence) != preparation['evidence']:
        raise ValueError('Actual replay differs from archived preparation')
    headers = {f'c{i}': h for i, h in enumerate(visible['table']['headers'])}
    original_ids = {f'r{i}' for i in range(len(visible['table']['rows']))}
    grouped = False
    steps = []
    meaningful = False
    for i, item in enumerate(trace):
        op = item['operation']
        before, after = item['before'], item['after']
        declared = raise_operation(op, FOUR_TYPES)
        kind = op['op']
        meaningful |= kind not in ('project', 'abstract')
        entry = {'step': i, 'operation': declared,
                 'column_meanings': {c: headers[c] for c in sorted(reads(op))},
                 'input_row_count': len(before['rows']), 'output_row_count': len(after['rows']),
                 'input_domain': 'derived_groups' if grouped else 'original_rows',
                 'full_original_row_domain': None if grouped else set(before['row_ids']) == original_ids}
        if kind == 'select' and op.get('mode') == 'extreme':
            column = op['column']
            entry['numeric_extreme'] = {
                'column': column, 'which': op.get('which', 'max'),
                'matched_value': deepcopy(after['rows'][0][column]) if after['rows'] else None,
                'all_tied_rows_retained_at_this_step': len(after['rows'])}
        if kind == 'sort':
            entry['ordering_type'] = op.get('type', 'text')
        steps.append(entry)
        if kind == 'project':
            headers = {c: headers[c] for c in op['columns']}
        elif kind == 'group_aggregate':
            previous = dict(headers)
            headers = {c: previous[c] for c in op.get('by', [])}
            for agg in op['aggregations']:
                argument = previous[agg['column']] if agg.get('column') else 'rows'
                headers[agg['as']] = f"{agg['as']} = {agg['fn']}({argument})"
            grouped = True
    receipt = None
    if meaningful:
        receipt = {'role': 'actual executed operations and their scope; not a statement label',
                   'original_table_row_count': len(original_ids), 'steps': steps,
                   'operation_execution_verified': True, 'question_semantics_verified': False}
    return receipt, state, trace


def qa_messages(sample, preparation, arm):
    """仅给WikiTQ/TabFact新增数据字段，原证据与QA系统提示不变。

    不把已结束的FeTaQA五题提示对照换个名字再跑；此视图未启用为默认。
    """
    if sample.get('dataset') not in ('wikitq', 'tabfact'):
        raise ValueError('Receipt QA study is restricted to WikiTQ and TabFact')
    receipt, state, trace = replay_receipt(sample, preparation)
    visible = public(sample)
    rows = source_rows(visible, state, preparation['operations'])
    messages = original_qa(visible, rows, arm)
    if receipt is not None:
        payload = json.loads(messages[1]['content'])
        payload['execution_receipt'] = receipt
        messages[1]['content'] = json.dumps(payload, ensure_ascii=False, allow_nan=False)
    return messages, receipt, trace


def answer(sample, preparation, model, cfg):
    """独立QA入口：复用原一次共享修复预算，绝不重新调用教师。

    answer_arm继续负责失败保留、答案类型校验及分阶段成本。收据由闭包
    从已绑定的原表和计划重放，模型看不到reference或离线正确性标签。
    计划失败时该闭包不会被调用，因此原失败仍在总分母内。
    """
    from .accuracy import repair_feedback
    from .representation import answer_arm
    from .row_abstracts import CallLedger

    if sample.get('dataset') not in ('wikitq', 'tabfact'):
        raise ValueError('Receipt QA study is restricted to WikiTQ and TabFact')
    empty = CallLedger(None).metrics
    empty['total_seconds'] = 0.0
    result = answer_arm(
        sample, preparation, {'status': 'disabled', 'descriptions': [], 'metrics': empty},
        'template', model, cfg,
        message_builder=lambda visible, rows, arm: qa_messages(visible, preparation, arm)[0],
        feedback_builder=repair_feedback)
    result.update(method=METHOD, method_hash=method_spec()['method_hash'],
                  new_teacher_calls=0, training_approved=False)
    return result
