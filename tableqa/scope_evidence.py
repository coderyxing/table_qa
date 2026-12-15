"""候选范围保留的独立规划候选；审计仅告警，不批准链或硬拒绝空集。

逐步复执行已有原子操作，记录空集的形成位置，以及排他问题筛掉竞争值的
位置。关键词只定位待审风险，不能代替题意声明或人工合法性标签。
"""
import re

from .accuracy import semantic_warnings
from .accuracy_repair import transform_plan, answer as original_answer, spec
from .core import TableState, run_plan
from .data import digest
from .row_abstracts import predict_row_qa
from .accuracy import repair_feedback

METHOD = 'scope-evidence-preserving-plan-v1'
RULES = '''
Preserve separate evidence for every clause before handing data to QA.
Different requested values of one column are alternatives to retain, not consecutive
eq filters. For separate per-year counts, group by year and retain all requested years;
do not filter to year A and then filter that reduced state to year B.
For only/all/each/no claims, preserve the relevant comparison population and possible
counterexamples. Selecting the named entity proves neither uniqueness nor universality.
An empty selection may be a legitimate result, but it is not evidence for an unrelated
missing value or a missing clause. Do not invent absent evidence.
Synthetic example: Year c0, Event c1; rows [2003,A],[2004,B],[2004,C].
To check one event in 2003 and two in 2004, count grouped by c0 and retain BOTH groups.
Synthetic example: Year c0, Country c1; rows [2005,North],[2005,South].
To check "only North in 2005", retain both country values after selecting 2005.
Use the existing four operation types only. Do not output a verdict during preparation.
'''


def audit(sample, operations):
    """重建实际中间状态；源表为空不算删空，竞争域告警不声称计划必错。"""
    state = TableState.from_table(sample['table'])
    exclusive = bool(re.search(r'\b(only|all|each|every|none|no)\b', sample['question'], re.I))
    events = []
    for index, operation in enumerate(operations):
        before = state
        state, _ = run_plan(state, [operation], dependency=False)
        details = {'step':index, 'operation_hash':digest(operation),
                   'before_rows':len(before.rows), 'after_rows':len(state.rows)}
        if before.rows and not state.rows:
            events.append(dict(details, code='SELECTION_BECAME_EMPTY'))
        if exclusive and operation.get('op') == 'filter':
            column = operation['column']
            prior = {digest(r[column]) for r in before.rows}
            remaining = {digest(r[column]) for r in state.rows}
            if len(prior) > 1 and prior - remaining:
                events.append(dict(details, code='CHECK_COMPARISON_POPULATION', column=column,
                                   distinct_values_before=len(prior),
                                   distinct_values_after=len(remaining)))
    return {'method':METHOD, 'policy':'warning-only', 'semantic_approval':False,
            'source_table_hash':digest(sample['table']), 'operations_hash':digest(operations),
            'events':events, 'final_rows':len(state.rows)}


def transform(sample, messages):
    """在调用记账前构造候选提示；保留 R2 的无损数组与原有预算。"""
    result = transform_plan(sample, messages, 'R2')
    result[0]['content'] += '\n' + RULES
    return result


def identity(cfg):
    """方法身份绑定继承配置及新增提示，防止与旧 R2 记录混用。"""
    return digest({'method':METHOD, 'base':spec('R2',cfg), 'rules':RULES})


def prepare(sample, model, cfg):
    """只改变模型规划提示；执行、修复上限及四类公开操作均沿用原入口。"""
    result = predict_row_qa(sample,model,cfg,preparation_only=True,
                          prompt_transform=transform,feedback_builder=repair_feedback)
    result['condition_audit'] = semantic_warnings(sample,result)
    result['scope_evidence_audit'] = audit(sample,result['operations']) if result['status']=='prepared' else None
    result.update(scope_method=METHOD,scope_method_hash=identity(cfg),training_approved=False)
    return result


def answer(sample, preparation, model, cfg):
    """QA 不加诊断提示、不看参考；候选记录只能接回同方法与配置。"""
    if preparation.get('scope_method_hash') != identity(cfg) or preparation.get('scope_method') != METHOD:
        raise ValueError('Scope method/configuration differs')
    if preparation['status']=='prepared' and preparation.get('scope_evidence_audit') != audit(sample,preparation['operations']):
        raise ValueError('Scope evidence audit differs')
    result = original_answer(sample,preparation,model,cfg,'R2')
    result.update(scope_method=METHOD,scope_method_hash=identity(cfg),training_approved=False)
    return result
