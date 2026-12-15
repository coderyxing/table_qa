"""定位/路由的独立机制对照：不按参考答案选路径，不把一致见证称题意正确。

always_text 省略规划；adaptive/always_symbolic 先做同一规划。各路径调用数
不同，必须按真实账本报告。原表超限仍失败，不静默截表或获得额外修复。
"""
from copy import deepcopy

from .accuracy import direct_preparation, semantic_warnings
from .accuracy_repair import answer as raw_answer
from .domain_pipeline import prepare,answer,audit
from .domain_supervision import require
from .row_domain_codec import decode


def localization_metrics(declared, expected, row_count):
    """同一已对齐步骤的原行集合指标；顺序/聚合单位另报，不能被F1替代。"""
    scores={}
    for side in ['input_rows','output_rows']:
        actual=decode(declared[side],row_count);gold=decode(expected[side],row_count)
        if actual is None or gold is None:
            scores[side]={'known':False,'exact':None,'precision':None,'recall':None,'f1':None}
            continue
        a,b=set(actual),set(gold);hit=len(a&b)
        precision=hit/len(a) if a else float(not b)
        recall=hit/len(b) if b else float(not a)
        scores[side]={'known':True,'exact':a==b,'precision':precision,'recall':recall,
                     'f1':2*precision*recall/(precision+recall) if precision+recall else 0.}
    scores['ordered_units_exact']=all(declared['witness'].get(k)==expected['witness'].get(k)
                                      for k in ['input_units','output_units'])
    scores['witness_exact']=declared['witness']==expected['witness']
    scores['semantic_correctness']='requires independently approved target; metric alone is not approval'
    return scores


def route(sample, preparation, policy):
    """决策仅看真实执行/声明一致性；空集转原表复核而非一律判假。"""
    require(policy in {'always_symbolic','always_text','adaptive'},'Unknown routing policy')
    if policy=='always_text':return {'path':'text','reason':'fixed_text_control'}
    if policy=='always_symbolic':return {'path':'symbolic','reason':'fixed_symbolic_control'}
    if preparation['status']!='prepared':return {'path':'text','reason':'execution_failed'}
    checked=audit(sample,preparation,preparation['domain_group'])
    if checked['status']!='matched':return {'path':'text','reason':'domain_not_verified'}
    if semantic_warnings(sample,preparation)['equality_conflicts']:
        return {'path':'text','reason':'contradictory_filters'}
    from .representation import restored_rows
    if not restored_rows(sample,preparation):return {'path':'text','reason':'empty_evidence_recheck'}
    return {'path':'symbolic','reason':'execution_and_declared_domain_match'}


def predict(sample, planner, qa, cfg, group='B3', policy='adaptive', *, wire_format='full-v1'):
    """同题一次全程修复。保留实际原规划失败，不伪造成成功符号准备。"""
    require(cfg.max_repairs==1,'One shared repair required')
    if policy=='always_text':
        preparation=None
    else:
        preparation=prepare(sample,planner,cfg,group,wire_format=wire_format)
    decision=route(sample,preparation,policy)
    if decision['path']=='symbolic':
        result=answer(sample,preparation,qa,cfg,group,wire_format=wire_format)
    else:
        remaining=deepcopy(cfg)
        used=preparation['metrics']['repairs'] if preparation else 0
        remaining.max_repairs-=used
        result=raw_answer(sample,direct_preparation(sample),qa,remaining,'R2')
        if preparation:
            # 原表QA阶段账本与规划阶段相加；不把规划失败藏进零成本fallback。
            for key in ['model_calls','repairs','input_tokens','output_tokens','model_seconds',
                        'total_seconds','input_context_overflow','output_limit_hits']:
                a,b=result['metrics'][key],preparation['metrics'][key]
                result['metrics'][key]=a+b if a is not None and b is not None else None
    result.update(routing_method='domain-mechanical-routing-v1',routing_policy=policy,
                  routing_decision=decision,routing_preparation=preparation,
                  training_approved=False,default_changed=False)
    return result
