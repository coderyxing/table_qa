"""一次预算内的参考答案隔离教师复查，原候选与复查成本分开留存。

仅复查已准备成功且尚未用修复预算的候选。修订作为最终候选重新执行，
失败不回退到旧候选；已失败或已用预算的题保持原准备，并留在总分母。
"""
from copy import deepcopy
from dataclasses import replace
import json
from .accuracy_repair import transform_plan
from .accuracy import semantic_warnings
from .data import digest
from .row_abstracts import predict_row_qa

METHOD = 'single-budget-teacher-review-v1'
RULES = '''Review the proposed plan against the question and original table before committing it.
Check every requested entity, time period, condition, negation and part of the answer.
Check that retained rows and columns contain sufficient evidence, including names, dates,
units, notes and relations. An executable plan can still omit necessary facts.
If correct, return the same plan. Otherwise return a corrected complete four-type JSON plan.
Do not answer the question, generate descriptions or use outside facts. Use at most 8 operations.
This is the final revision; no further plan or QA repair is available.
'''


def eligible(original, cfg):
    return original['status'] == 'prepared' and original['metrics']['repairs'] == 0 and cfg.max_repairs == 1


def review_messages(sample, messages, original):
    """只使用公开原表、候选参数和执行后行列ID，不输入审核／答案标签。"""
    result = transform_plan(sample, messages, 'R1')
    result[0]['content'] += '\n' + RULES
    payload = json.loads(result[1]['content'])
    payload['proposed_operations'] = original['operation_chain']
    last = original['trace'][-1]['after']
    payload['proposed_result'] = {'columns': last['columns'], 'row_ids': last['row_ids']}
    original_columns = {f'c{i}' for i in range(len(sample['table']['headers']))}
    if not set(last['columns']) <= original_columns:
        # 聚合结果不能仅靠原行ID读出；同时提供程序实际计算得到的值。
        payload['proposed_result']['rows'] = last['rows']
    result[1]['content'] = json.dumps(payload, ensure_ascii=False, separators=(',', ':'))
    return result


def initial_review_messages(sample, original, cfg):
    """CPU预算预检与真实首次复查逐字一致。"""
    from .core import TableState
    from .inference import public, context, system_prompt
    from .operation_language import FOUR_TYPES
    x = public(sample); state = TableState.from_table(x['table'])
    messages = [{'role':'system','content':system_prompt(cfg.mode,cfg.typed_quantities,
        cfg.semantic_extract,cfg.tool_demonstrations,FOUR_TYPES)},
        {'role':'user','content':context(x,state,[],cfg.mode,cfg.compact,cfg.evidence,
        cfg.max_block,readable_evidence=cfg.readable_evidence,operation_protocol=FOUR_TYPES)}]
    return review_messages(x,messages,original)


def review_preparation(sample, original, model, cfg):
    """复用原首次候选，新增调用消耗唯一修复机会，随后QA无额外修复。"""
    if not eligible(original, cfg):
        result = deepcopy(original)
        result.update(review_method=METHOD, review_status='ineligible',
                      first_preparation_hash=digest(original))
        return result
    result = predict_row_qa(sample, model, replace(cfg, max_repairs=0), preparation_only=True,
        prompt_transform=lambda s, m: review_messages(s, m, original))
    revision = deepcopy(result['metrics']); before = original['metrics']
    # 旧阶段来自冻结产物，其成本复用；不得冒充新测端到端延迟。
    for key in ['model_calls','input_tokens','output_tokens','cache_hits','model_seconds',
                'execute_seconds','verify_seconds','preprocess_seconds','total_seconds',
                'input_context_overflow','output_limit_hits']:
        a, b = before.get(key), revision.get(key)
        result['metrics'][key] = a+b if a is not None and b is not None else None
    result['metrics']['repairs'] = before['repairs'] + 1
    for key in ['phase_calls','phase_model_seconds']:
        values = deepcopy(before[key])
        values['plan_review'] = revision[key].get('plan', 0)
        result['metrics'][key] = values
    result.update(review_method=METHOD, review_status='attempted',
        first_preparation_hash=digest(original), first_preparation_metrics=deepcopy(before),
        review_metrics=revision, reused_first_stage_cost=True)
    result['condition_audit'] = semantic_warnings(sample, result)
    return result
