"""TabFact独立策略候选：合成few-shot、两次共享修复和警告触发复核。

仍为32B选原四类操作、程序执行、原3B回答；无DPO/权重训练。复核
读取原表和机械风险提示，不把空集或关键词警告判作错误/正确性证明。
"""
from dataclasses import asdict, replace
import json
from time import perf_counter

from .accuracy import ARMS, repair_feedback, semantic_warnings
from .accuracy_repair import transform_plan, qa_messages, PLAN_RULES, QA_BASE, QA_TASK
from .core import ExecutionError, TableState, run_plan
from .data import digest, example
from .inference import public, parse
from .operation_language import FOUR_TYPES, decode_operations, encode_operations
from .representation import answer_arm, finish_metrics, failure_record
from .row_abstracts import CallLedger, predict_row_qa, source_rows
from .semantic_plan_revision import REVIEW_SYSTEM, review_messages, _merge_metrics

METHOD = 'tabfact-warning-reflexion-fewshot-v1'
VARIANTS = ('baseline','budget2','fewshot','reflection','both')


def configuration(base, variant):
    """预算增加是独立因素，不把更多调用的收益全归给算法。"""
    if variant not in VARIANTS:
        raise ValueError('Unknown TabFact strategy variant')
    return replace(base,max_repairs=1 if variant in ('baseline','fewshot') else 2)


def synthetic_examples():
    """两条研究者构造的完整实例；公开链经真实执行，标签另按原表计算。"""
    records = []
    specifications = [
        (['Year','Team','Count'],[['2041','Dawn','4'],['2042','Dawn','6'],['2043','Nix','9']],
         'Dawn has Count 4 in 2041 and Count 6 in 2042.',
         [{'op':'Select_key_rows','mode':'filter','column':'c1','cmp':'eq','value':'Dawn','type':'text'},
          {'op':'Select_key_rows','mode':'filter','column':'c0','cmp':'in','value':['2041','2042'],'type':'text'},
          {'op':'Generate_key_rows_abstract'}]),
        (['Region','Measure'],[['Birch','9'],['Iris','14'],['Quartz','7']],
         'Birch has the largest Measure.',
         [{'op':'Select_key_rows','mode':'extreme','column':'c1','which':'max'},
          {'op':'Generate_key_rows_abstract'}])]
    for i,(headers,rows,question,operations) in enumerate(specifications):
        sample=example('tabfact','train',f'synthetic-strategy-{i}','synthetic',headers,rows,question,0)
        atomic=decode_operations(operations,FOUR_TYPES)
        state,trace=run_plan(TableState.from_table(sample['table']),atomic)
        if i==0:
            checks=[row for row in rows if row[1]=='Dawn' and row[0] in ('2041','2042')]
            target=int(len(checks)==2 and {r[0]:r[2] for r in checks}=={'2041':'4','2042':'6'})
        else:
            target=int(int(rows[0][1])==max(int(row[1]) for row in rows))
        qa=qa_messages(sample,source_rows(public(sample),state,atomic),ARMS['tabfact'])
        records.append({'synthetic_only':True,'table':sample['table'],'question':question,
                        'operations':operations,'executed_trace':trace,
                        'qa_evidence':json.loads(qa[1]['content'])['evidence'],
                        'qa_output':{'answer':target}})
    if [r['qa_output']['answer'] for r in records]!=[1,0]:
        raise ValueError('Synthetic example proof differs')
    return records


def spec(cfg, variant):
    if (variant not in VARIANTS or cfg.operation_protocol!=FOUR_TYPES or cfg.mode!='A4'
            or cfg.max_repairs!=(1 if variant in ('baseline','fewshot') else 2)
            or cfg.max_operations!=8 or cfg.typed_quantities or cfg.semantic_extract or cfg.tool_demonstrations):
        raise ValueError('Explicit TabFact A4 variant and shared repair budget required')
    return {'method':METHOD,'variant':variant,'settings':asdict(cfg),
            'fewshot_hash':digest(synthetic_examples()) if variant in ('fewshot','both') else None,
            'original_rules_hash':digest([PLAN_RULES,QA_BASE,QA_TASK]),
            'reflection_prompt_hash':digest(REVIEW_SYSTEM),
            'reflection_route':'empty_result_or_existing_warning; never semantic conviction',
            'reflection_attempts_max':1 if variant in ('reflection','both') else 0,
            'max_pipeline_attempts':cfg.max_repairs+2,'teacher_chain_approved':False,
            'model_summaries':False,'planner':'retained32B','answerer':'retained3B'}


def _plan_transform(sample,messages,variant):
    result=transform_plan(sample,messages,'R2')
    if variant in ('fewshot','both'):
        shots=[{k:r[k] for k in ('table','question','operations')} for r in synthetic_examples()]
        result[0]['content']+='\nSynthetic solved examples (not this question):\n'+json.dumps(shots,ensure_ascii=False,separators=(',',':'))
    return result


def _qa_messages(sample,rows,arm,variant):
    result=qa_messages(sample,rows,arm)
    if variant in ('fewshot','both'):
        shots=[{k:r[k] for k in ('question','qa_evidence','qa_output')} for r in synthetic_examples()]
        result[0]['content']+='\nSynthetic QA examples (one supported, one refuted):\n'+json.dumps(shots,ensure_ascii=False,separators=(',',':'))
    return result


def prepare(sample,model,cfg,variant):
    identity=spec(cfg,variant)
    if sample['dataset']!='tabfact':raise ValueError('Initial strategy candidate is TabFact-only')
    value=predict_row_qa(sample,model,cfg,preparation_only=True,
        prompt_transform=lambda s,m:_plan_transform(s,m,variant),feedback_builder=repair_feedback)
    value.update(method=METHOD,method_hash=digest(identity),public_source_hash=digest(public(sample)),
                 training_approved=False,teacher_chain_approved=False)
    audit=semantic_warnings(sample,value);value['condition_audit']=audit
    info={'decision':'not_enabled','calls':0,'warning_only':True,'semantic_correctness':'not_proven'}
    value['strategy_reflection']=info
    if variant not in ('reflection','both'):return value
    if value['status']!='prepared':info['decision']='skip_failed_plan';return value
    if value['metrics']['repairs']>=cfg.max_repairs:info['decision']='skip_shared_budget_exhausted';return value
    x=public(sample);initial=TableState.from_table(x['table']);state,_=run_plan(initial,value['operations'])
    flags=list(audit['warnings'])
    if not state.rows:flags.append('EMPTY_EXECUTED_RESULT_CAN_BE_LEGAL')
    info['risk_flags']=flags
    if not flags:info['decision']='skip_no_risk_flag';return value
    messages=review_messages(x,initial,state,value)
    payload=json.loads(messages[1]['content'])
    payload['risk_feedback']={'warnings':flags,'violations_proven':False,
        'instruction':'Check against the full source. Empty evidence can be correct; retain a valid plan unchanged.'}
    messages[1]['content']=json.dumps(payload,ensure_ascii=False,separators=(',',':'))
    ledger=CallLedger(model);ledger.metrics['repairs']=1;start=perf_counter();info['calls']=1
    try:
        response,entry=ledger.call(messages,'strategy_reflection')
        parsed=parse(response['text'])
        if set(parsed)!={'operations'}:raise ExecutionError('Reflection must return only operations')
        operations=decode_operations(parsed['operations'],FOUR_TYPES)
        if len(operations)>cfg.max_operations or operations[-1]['op']!='abstract':
            raise ExecutionError('Reflection requires a complete bounded preparation')
        if any(o.get('requires_feedback') for o in operations[1:]):
            raise ExecutionError('Reflection cannot bypass required feedback')
        began=perf_counter()
        try:new_state,trace=run_plan(initial,operations,dependency=cfg.dependency,evidence=cfg.evidence)
        finally:ledger.metrics['execute_seconds']+=perf_counter()-began
        info['decision']='unchanged' if operations==value['operations'] else 'revised'
        value.update(operations=operations,operation_chain=encode_operations(operations,FOUR_TYPES),
                     trace=trace,evidence=sorted(new_state.evidence) if cfg.evidence else [])
        value['condition_audit']=semantic_warnings(sample,value)
        entry['accepted']=True
    except (ValueError,KeyError,TypeError,RuntimeError,OSError,StopIteration) as exc:
        info.update(decision='failed_retain_committed_plan',failure=failure_record(exc))
        if ledger.trace and ledger.trace[-1]['response'] is not None:ledger.trace[-1]['error']=str(exc)
        from .models import ContextLimitError
        ledger.metrics['input_context_overflow']+=int(isinstance(exc,ContextLimitError))
    metrics=finish_metrics(ledger,start)
    value['metrics']=_merge_metrics(value['metrics'],metrics,len(value['operations']))
    value['generation_trace']+=ledger.trace;value['responses']+=ledger.responses
    info['metrics']=metrics
    return value


def answer(sample,preparation,model,cfg,variant):
    identity=spec(cfg,variant)
    if (sample['dataset']!='tabfact' or preparation.get('public_source_hash')!=digest(public(sample))
            or preparation.get('method_hash')!=digest(identity)):
        raise ValueError('Strategy source or variant differs')
    empty=CallLedger(None).metrics;empty['total_seconds']=0.0
    result=answer_arm(sample,preparation,{'status':'disabled','descriptions':[],'metrics':empty},
        ARMS['tabfact'],model,cfg,message_builder=lambda s,r,a:_qa_messages(s,r,a,variant),feedback_builder=repair_feedback)
    result.update(method=METHOD,variant=variant,method_hash=digest(identity),training_approved=False,
                  teacher_chain_approved=False,public_source_hash=digest(public(sample)))
    return result
