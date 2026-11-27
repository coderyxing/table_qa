"""第三章提分对照：任务读出、题意绑定和有界修复，绝不生成模型摘要。

这里只定义推理行为和可检查的不变量。语义告警不作为拦截或人工标签；
训练批准与确认集采用由离线研究流程决定，不能根据当前题参考答案路由。
"""
from copy import deepcopy
from dataclasses import asdict
import re

from .core import TableState
from .data import digest, table_fingerprint
from .inference import public
from .operation_language import FOUR_TYPES
from .representation import answer_arm, evidence_messages
from .row_abstracts import CallLedger, predict_row_qa, source_rows

METHOD = 'accuracy-no-summary-v1'
VARIANTS = ('baseline', 'A', 'AB', 'ABC', 'direct')
ARMS = {'wikitq': 'template', 'tabfact': 'template', 'fetaqa': 'table'}
TASK_RULES = {
    'short': '''The answer must be a flat JSON list of values in the evidence. Return every requested
answer, preserving entity/value associations and ties. Do not return column labels as values.
Synthetic example: evidence City=North; Score=7. Question: Which city? Output: {"answer":["North"]}.
An empty answer list is allowed only when supported by the evidence.''',
    'verification': '''Return exactly {"answer":1} when the statement is supported, otherwise {"answer":0}.
Use an integer, never a boolean, string, explanation or list. Evaluate all clauses, negation,
quantifiers and comparison direction. Synthetic example: City=North; Score=7.
Statement: North has score 8. Output: {"answer":0}.''',
    'freeform': '''Return exactly {"answer":"a nonempty factual sentence"}. The answer field MUST be
a nonempty JSON STRING, never a list, object, number, null or empty string. Answer all requested
parts in clear prose. Preserve entities, numbers, units and associations; add no outside facts.
Synthetic example: City=North; Score=7. Question: Describe North's score.
Output: {"answer":"North has a score of 7."}.'''
}
PLAN_RULES = '''
Before choosing parameters, resolve every explicit condition from the question against column IDs.
Keep all columns needed by subsequent filters, grouping, sorting, comparisons and final answering.
Repeated filters are AND. Use in/not_in for alternatives on the SAME column; never replace OR
across different columns with AND. If a relation cannot be expressed safely, retain its evidence
rows/columns for QA instead of inventing an unsupported operation or dropping the condition.
Respect not/except, before/after, at least/at most, units and time ranges. Do not infer from row order.
Sort direction must follow the question. Use extreme to retain ALL tied minima/maxima when needed;
first(1) after sorting is only appropriate when one result is requested and ties are not required.
Count rows only after the intended filters. Distinguish grouping count from a cell's numeric value.
Group aggregation destroys non-group columns: preserve every required grouping key and aggregate.
Use current c0/c1 IDs or actual aggregate output IDs, not guessed header names.
Do not emit an answer. Generate_key_rows_abstract hands ALL retained rows/columns directly to QA;
this workflow does not generate model descriptions. No new public operation types are allowed.
'''


def check_variant(variant):
    """拒绝未知实验名，避免误把拼写错误作为基线。"""
    if variant not in VARIANTS:
        raise ValueError('Unknown accuracy variant: ' + str(variant))


def method_spec(variant, cfg):
    """方法身份同时绑定提示文本、四类协议及实际推理设置。"""
    check_variant(variant)
    return {'method': METHOD, 'variant': variant, 'operation_protocol': FOUR_TYPES,
            'model_summary_enabled': False, 'representations': ARMS, 'settings': asdict(cfg),
            'qa_prompt_hash': digest(TASK_RULES if variant != 'baseline' else None),
            'plan_prompt_hash': digest(PLAN_RULES if variant in {'AB', 'ABC'} else None),
            'feedback_version': 'coded-v1' if variant == 'ABC' else 'original'}


def task_messages(sample, rows, arm):
    """沿用控制组证据结构，只增强任务提示；示例是固定合成数据。"""
    messages = evidence_messages(public(sample), rows, arm)
    messages[0]['content'] += '\nTask-specific output contract:\n' + TASK_RULES[sample['task']]
    return messages


def plan_messages(sample, messages):
    """只改变系统提示，不读取参考答案、审核标签或未来轨迹。"""
    result = deepcopy(messages)
    result[0]['content'] += PLAN_RULES
    return result


def repair_feedback(exc):
    """简短稳定错误码；修复不携带失败长文本，不增加一次修复预算。"""
    text = str(exc)
    lower = text.casefold()
    code = ('ANSWER_SCHEMA' if text.startswith('QA_SCHEMA:') else
            'UNKNOWN_COLUMN' if 'column' in lower else
            'NUMERIC_VALUE' if 'number' in lower or 'numeric' in lower else
            'OPERATION_BUDGET' if 'budget' in lower else
            'PLAN_SCHEMA' if isinstance(exc, (KeyError, TypeError)) else 'EXECUTION_ERROR')
    return {'code': code, 'error': text[:384], 'committed': False,
            'instruction': 'Correct the JSON or parameters against the supplied evidence; do not repeat committed work.'}


def semantic_warnings(sample, preparation):
    """保守地提示待审风险，不把关键词启发式当作违规证据或拒绝条件。"""
    question = sample['question'].casefold()
    ops = preparation.get('operations', [])
    warnings = []
    if re.search(r'\b(not|except|neither|nor)\b', question):
        warnings.append('CHECK_NEGATION')
    if re.search(r'\b(and|or)\b', question):
        warnings.append('CHECK_MULTIPLE_CONDITIONS')
    if any(o.get('op') == 'select' and o.get('mode') in {'first', 'last'} for o in ops):
        warnings.append('CHECK_POSITION_AND_TIES')
    if any(o.get('op') == 'group_aggregate' for o in ops):
        warnings.append('CHECK_AGGREGATE_DOMAIN')
    conflicts=contradictory_equalities(ops)
    if conflicts:warnings.append('CHECK_CONTRADICTORY_EQUALITIES')
    return {'policy': 'warning-only', 'verified_semantics': False, 'warnings': warnings,
            'equality_conflicts':conflicts}


def contradictory_equalities(operations):
    """同一未改写列上的不同等值筛选必然取交集；只告警，不擅自改成OR。

    验证题可能有意构造空结果，因此这种情况不能直接作为硬拒绝依据。
    聚合或派生改写列后重置约束，避免把不同阶段同名列混为一谈。
    """
    from .core import number,ExecutionError
    seen={};result=[]
    for step,op in enumerate(operations):
        if op.get('op')=='group_aggregate':seen.clear()
        elif op.get('op')=='derive':
            for key in list(seen):
                if key[0]==op.get('as'):seen.pop(key)
        elif op.get('op')=='filter' and op.get('cmp')=='eq':
            kind=op.get('type','text');column=op.get('column');raw=op.get('value')
            try:value=number(raw) if kind=='number' else str(raw).casefold()
            except ExecutionError:continue
            key=(column,kind)
            if key in seen and seen[key][0]!=value:
                old=seen[key]
                result.append({'column':column,'type':kind,'first_step':old[1],
                               'second_step':step,'first_value':old[2],'second_value':raw})
            else:seen[key]=(value,step,raw)
    return result


def prepare(sample, model, cfg, variant):
    """A沿用原准备；AB增加题意约束；ABC仅再改变修复反馈。"""
    check_variant(variant)
    if variant == 'direct':
        raise ValueError('Direct control does not use a model-generated preparation')
    result = predict_row_qa(sample, model, cfg, preparation_only=True,
        prompt_transform=plan_messages if variant in {'AB', 'ABC'} else None,
        feedback_builder=repair_feedback if variant == 'ABC' else None)
    result['condition_audit'] = semantic_warnings(sample, result)
    return result


def direct_preparation(sample):
    """真实执行单个交接操作，保留整张原表；不伪造模型调用。"""
    from .core import run_plan
    state, trace = run_plan(TableState.from_table(sample['table']), [{'op': 'abstract'}])
    metrics = CallLedger(None).metrics
    metrics.update(total_seconds=0., operation_count=1, summary_rows=0)
    return {'status': 'prepared', 'operations': [{'op': 'abstract'}], 'metrics': metrics,
            'trace': trace, 'generation_trace': [], 'failure': None,
            'source_rows': source_rows(public(sample), state, [{'op': 'abstract'}])}


def answer(sample, preparation, model, cfg, variant):
    """共享一次修复预算；所有失败保留，不按参考答案选择推理路径。"""
    check_variant(variant)
    empty = CallLedger(None).metrics
    empty['total_seconds'] = 0.
    unused = {'status': 'disabled', 'descriptions': [], 'metrics': empty}
    arm = 'table' if variant == 'direct' else ARMS[sample['dataset']]
    result = answer_arm(sample, preparation, unused, arm, model, cfg,
        message_builder=task_messages if variant != 'baseline' else None,
        feedback_builder=repair_feedback if variant == 'ABC' else None)
    spec = method_spec(variant, cfg)
    result.update(method=METHOD, variant=variant, method_hash=digest(spec),
                  model_summary_enabled=False, training_approved=False)
    return result


def select_confirmation(candidates, prior, train_index, n=100, seed=2053):
    """按公开身份哈希选新开发表；不按可答性或答案筛选，超预算留给推理报告。"""
    excluded_ids = {s['table_id'] for s in prior} | set(train_index['table_ids'])
    excluded_fp = {table_fingerprint(s['table']) for s in prior} | set(train_index['fingerprints'])
    prior_questions = {(s['dataset'], s['id']) for s in prior}
    per_table = {}
    for s in candidates:
        if s['split'] != 'validation':
            raise ValueError('Confirmation must use dev/validation, never train or test')
        if ((s['dataset'], s['id']) in prior_questions or s['table_id'] in excluded_ids
                or table_fingerprint(s['table']) in excluded_fp):
            continue
        key = digest([seed, 'question', s['dataset'], s['id']])
        old = per_table.get(s['table_id'])
        if old is None or key < old[0]:
            per_table[s['table_id']] = (key, s)
    selected, seen = [], set()
    for _, s in sorted(per_table.values(), key=lambda p: digest([seed, 'table', p[1]['table_id']])):
        fp = table_fingerprint(s['table'])
        if fp not in seen:
            seen.add(fp)
            selected.append(s)
        if len(selected) == n:
            break
    if len(selected) != n:
        raise ValueError(f'Only {len(selected)} independent unseen dev tables, need {n}')
    return selected


def diagnose(sample, preparation, prediction, score=None):
    """机械事实与语义归因分开；不会把答错直接判作QA理解错误。"""
    failure = prediction.get('failure') or {}
    if preparation['status'] != 'prepared':
        category, certainty = 'plan_execution_failure', 'mechanical'
    elif failure.get('message', '').startswith('QA_SCHEMA:'):
        category, certainty = 'answer_format_error', 'mechanical'
    elif prediction['status'] != 'ok':
        category, certainty = 'pipeline_failure', 'mechanical'
    elif score == 1 and sample['task'] != 'freeform':
        category, certainty = 'answer_match_not_semantic_proof', 'automatic_score'
    else:
        category, certainty = 'pending_semantic_review', 'unverified'
    return {'dataset': sample['dataset'], 'id': sample['id'], 'table_id': sample['table_id'],
            'sample_hash': digest(sample), 'prediction_hash': digest(prediction),
            'primary_error': category, 'certainty': certainty,
            'secondary_tags': semantic_warnings(sample, preparation)['warnings'],
            'review_choices': ['condition_omission', 'wrong_rows_or_columns', 'aggregation_or_sort',
                               'insufficient_evidence', 'qa_understanding', 'no_error', 'uncertain'],
            'score': score, 'human_reviewed': False, 'training_approved': False}
