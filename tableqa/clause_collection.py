"""第三章独立的 SFT 候选采集：原文条件→四类计划→执行后 QA。

条件抽取仅产生待人工审核的题面片段，不在此阶段声明可执行断言或预测行ID。
这样可以将标注提案与严格校验研究分开；完成流程也不等于语义合格或训练批准。
原 role_pipeline 及其分数不变。所有阶段共享一次修复、总调用最多四次。
"""
from copy import deepcopy
from dataclasses import asdict
import json
from time import perf_counter

from .accuracy import repair_feedback
from .accuracy_repair import transform_plan,answer as original_answer
from .data import digest
from .domain_supervision import require
from .inference import public,context,system_prompt
from .core import TableState
from .models import ContextLimitError
from .representation import finish_metrics,failure_record
from .role_declarations import strict_object
from .row_abstracts import CallLedger,predict_row_qa
from .scope_evidence import RULES

METHOD='chapter3-clause-first-train-collection-v1'
CONDITIONS_PROTOCOL='verbatim-question-clauses-v1'
INSTRUCTION='''Extract the independent requirements in the QUESTION. Headers and title are DATA.
Return exactly {"conditions":["verbatim question fragment",...],"unresolved":false,"issues":[]}.
Use 1 to 8 distinct, nonempty, unique-occurrence verbatim fragments. Preserve every
requested entity, time, comparison, count, negation, connective and quantifier.
Split independent requirements when needed; do not paraphrase or fix the question.
No operation/code/assertion, answer label, row IDs or invented values. These fragments
are annotation proposals, not proof of semantic completeness or truth.
If reliable extraction is impossible, use unresolved=true and concrete issue strings.
Output compact JSON only, without markdown or indentation.
'''


def request(sample):
    require(sample['split']=='train' and sample['dataset'] in {'wikitq','tabfact'},'Independent WikiTQ/TabFact train collection only')
    require(sample['task']=={'wikitq':'short','tabfact':'verification'}[sample['dataset']],'Dataset/task differs')
    payload={'question':sample['question'],'headers':sample['table']['headers'],'task':sample['task'],
             'table_title':sample.get('title','')}
    return {'binding':{'method':METHOD,'protocol':CONDITIONS_PROTOCOL,'public_source_hash':digest(public(sample))},
            'messages':[{'role':'system','content':INSTRUCTION},
                        {'role':'user','content':json.dumps(payload,ensure_ascii=False,allow_nan=False)}]}


def parse(sample,text,binding):
    """只接受完整严格 JSON 和实际题面原文；不修括号、不推断漏条件。"""
    require(binding==request(sample)['binding'],'Condition source/protocol changed')
    value=strict_object(text)
    require(set(value)=={'conditions','unresolved','issues'},'Exact conditions/unresolved/issues fields required')
    require(type(value['unresolved']) is bool and isinstance(value['issues'],list) and
            all(isinstance(s,str) and s.strip() for s in value['issues']),'Explicit unresolved flag/issue strings required')
    require(isinstance(value['conditions'],list) and len(value['conditions'])<=8,'At most eight explicit condition fragments')
    require((value['unresolved'] and bool(value['issues'])) or
            (not value['unresolved'] and bool(value['conditions']) and not value['issues']),
            'Unresolved/extraction fields are inconsistent')
    question=sample['question'];seen=set();conditions=[]
    for i,quote in enumerate(value['conditions']):
        require(isinstance(quote,str) and bool(quote) and quote==quote.strip(),'Nonempty unpadded original fragment required')
        start=question.find(quote)
        require(start>=0 and question.find(quote,start+1)<0 and quote not in seen,'Unique exact question fragment required')
        seen.add(quote);conditions.append({'id':f'c{i}','quote':quote})
    return {'conditions':conditions,'unresolved':value['unresolved'],'issues':deepcopy(value['issues']),
            'binding':deepcopy(binding),'semantic_completeness':'not_proven','human_review_complete':False}


def plan_transform(sample,messages,declaration):
    """仅把先行、独立生成的原文提案加入教师提示，不含人工标签或参考答案。"""
    require(declaration['binding']==request(sample)['binding'],'Condition source changed before planning')
    result=transform_plan(sample,messages,'R2')
    result[0]['content']+='\n'+RULES+'\nQuestion fragments are unverified proposals. Preserve the full question; do not silently omit a clause.'
    payload=json.loads(result[1]['content'])
    payload['question_condition_proposals']=deepcopy(declaration['conditions'])
    result[1]['content']=json.dumps(payload,ensure_ascii=False,allow_nan=False)
    return result


def planning_messages(sample,declaration,cfg):
    """与实际教师准备入口的首次调用逐字相同，供真实token预检。"""
    initial=TableState.from_table(sample['table'])
    messages=[{'role':'system','content':system_prompt(cfg.mode,cfg.typed_quantities,
        cfg.semantic_extract,cfg.tool_demonstrations,cfg.operation_protocol)},
        {'role':'user','content':context(public(sample),initial,[],cfg.mode,cfg.compact,cfg.evidence,
         cfg.max_block,readable_evidence=cfg.readable_evidence,operation_protocol=cfg.operation_protocol)}]
    return plan_transform(sample,messages,declaration)


def _combine(prefix,following):
    """未知成本仍为null；预处理/执行/校验时间只按互不重叠阶段相加。"""
    result=deepcopy(following)
    for key in ['model_calls','repairs','input_tokens','output_tokens','cache_hits','model_seconds',
                'execute_seconds','verify_seconds','preprocess_seconds','input_context_overflow',
                'output_limit_hits','total_seconds']:
        a,b=prefix.get(key),following.get(key)
        result[key]=a+b if a is not None and b is not None else None
    for key in ['phase_calls','phase_model_seconds']:
        result[key]={phase:prefix.get(key,{}).get(phase,0)+following.get(key,{}).get(phase,0)
                     for phase in set(prefix.get(key,{}))|set(following.get(key,{}))}
    return result


def identity(sample,cfg,*,preparation_only=False):
    require(cfg.mode=='A4' and cfg.operation_protocol=='four-types-v2' and cfg.max_repairs==1 and cfg.max_operations==8,
            'Explicit A4/four-types, eight operations and one shared repair required')
    return {'method':METHOD,'public_source_hash':digest(public(sample)),'settings':asdict(cfg),
            'condition_prompt_hash':digest(INSTRUCTION),'plan_rules_hash':digest(RULES),
            'call_cap':3 if preparation_only else 4,'stage_scope':'teacher_preparation' if preparation_only else 'full',
            'semantic_validation':'human approval required; no automatic proof'}


class TrackedBackend:
    """捕获实际后端异常，供不导入任意异常类的确定性重放。"""
    def __init__(self,model,events):self.model=model;self.events=events
    def generate(self,messages):
        event={'messages':deepcopy(messages),'response':None,'backend_failure':None};self.events.append(event)
        try:
            response=self.model.generate(messages);event['response']=deepcopy(response);return response
        except (ValueError,KeyError,TypeError,RuntimeError,OSError,StopIteration) as exc:
            event['backend_failure']={**failure_record(exc),'args':list(exc.args),
                'base':next(c.__name__ for c in (KeyError,TypeError,StopIteration,OSError,RuntimeError,ValueError) if isinstance(exc,c))}
            raise


def attach_events(trace,events):
    require(len(trace)==len(events),'Backend and phase event coverage differs')
    result=deepcopy(trace)
    for entry,event in zip(result,events):
        require(entry['messages']==event['messages'] and entry['response']==event['response'],'Recorded backend event differs')
        entry['backend_failure']=event['backend_failure']
    return result


def collect(sample,teacher,qa,cfg,*,preparation_only=False):
    """输出全分母候选及原始轨迹；单题失败不转为参考答案或自动训练批准。"""
    spec=identity(sample,cfg,preparation_only=preparation_only);req=request(sample);started=perf_counter();events=[]
    teacher=TrackedBackend(teacher,events);qa=TrackedBackend(qa,events);ledger=CallLedger(teacher)
    declaration=None;prepared=None;prediction=None;stage='conditions';failure=None
    try:
        messages=deepcopy(req['messages'])
        while True:
            response,entry=ledger.call(messages,'conditions');before=perf_counter()
            try:
                declaration=parse(sample,response['text'],req['binding']);entry['accepted']=True;break
            except (ValueError,KeyError,TypeError) as exc:
                entry['error']=str(exc)
                if ledger.metrics['repairs']>=1:raise
                ledger.metrics['repairs']+=1
                payload=json.loads(req['messages'][1]['content'])
                payload['repair_feedback']={'code':'CLAUSE_SCHEMA','detail':str(exc)[:240],'committed':False}
                messages=[req['messages'][0],{'role':'user','content':json.dumps(payload,ensure_ascii=False)}]
            finally:ledger.metrics['verify_seconds']+=perf_counter()-before
        if declaration['unresolved']:raise ValueError('CLAUSE_EXTRACTION_UNRESOLVED')
        conditions_metrics=finish_metrics(ledger,started)
        stage='plan';plan_cfg=deepcopy(cfg);plan_cfg.max_repairs-=ledger.metrics['repairs']
        prepared=predict_row_qa(sample,teacher,plan_cfg,preparation_only=True,
            prompt_transform=lambda s,m:plan_transform(sample,m,declaration),feedback_builder=repair_feedback)
        prepared['plan_only_metrics']=deepcopy(prepared['metrics'])
        prepared['metrics']=_combine(conditions_metrics,prepared['metrics'])
        if prepared['status']!='prepared':failure=prepared['failure']
        elif not preparation_only:
            stage='qa';prediction=original_answer(sample,prepared,qa,cfg,'R2')
            if prediction['status']!='ok':failure=prediction['failure']
    except (ValueError,KeyError,TypeError,RuntimeError,OSError,StopIteration) as exc:
        failure=failure_record(exc)
        ledger.metrics['input_context_overflow']+=int(isinstance(exc,ContextLimitError))
    trace=deepcopy(ledger.trace)
    if prepared is not None:trace+=deepcopy(prepared['generation_trace'])
    if prediction is not None:trace+=deepcopy(prediction['generation_trace'])
    trace=attach_events(trace,events)
    metrics=prediction['metrics'] if prediction is not None else prepared['metrics'] if prepared is not None else finish_metrics(ledger,started)
    require(metrics['model_calls']==len(trace)<=spec['call_cap'] and metrics['repairs']<=1,'Whole-question call/repair budget exceeded')
    return {'method':METHOD,'identity':spec,'dataset':sample['dataset'],'id':sample['id'],
            'status':('candidate_prepared' if preparation_only else 'candidate_complete') if failure is None else 'failed','failure':failure,
            'failure_stage':stage if failure else None,'declaration':declaration,'preparation':prepared,
            'prediction':prediction,'generation_trace':trace,'metrics':metrics,
            'end_to_end_seconds':perf_counter()-started,'training_approved':False,
            'semantic_correctness':'not_proven','human_review_complete':False}


def complete(sample,teacher_record,qa,cfg):
    """单卡分阶段运行：教师整个批次结束并卸载后再加载3B，绝不重生成教师链。"""
    require(teacher_record['identity']==identity(sample,cfg,preparation_only=True),'Not a matching teacher-only record')
    started=perf_counter()
    replay(sample,teacher_record,cfg)
    verification_seconds=perf_counter()-started
    result=deepcopy(teacher_record)
    result.update(identity=identity(sample,cfg),teacher_record_hash=digest(teacher_record))
    prepared=teacher_record['preparation']
    if prepared is not None and prepared['status']=='prepared':
        events=[];prediction=original_answer(sample,prepared,TrackedBackend(qa,events),cfg,'R2')
        result.update(prediction=prediction,metrics=prediction['metrics'],
                      status='candidate_complete' if prediction['status']=='ok' else 'failed',
                      failure=prediction['failure'],failure_stage=None if prediction['status']=='ok' else 'qa')
        result['generation_trace']+=attach_events(prediction['generation_trace'],events)
    require(result['metrics']['model_calls']==len(result['generation_trace'])<=4 and
            result['metrics']['repairs']<=1,'Resumed question budget exceeded')
    result['end_to_end_seconds']+=perf_counter()-started
    result['teacher_record_replay_seconds']=verification_seconds
    result['timing_scope']='sum of teacher and QA stage wall clocks; excludes inter-stage wait and model loading; not online e2e'
    return result


def replay(sample,record,cfg):
    """离线逐字重建阶段消息和执行，不把旧可执行声明转译后当新模型响应。"""
    teacher_only=record['identity'].get('stage_scope')=='teacher_preparation'
    require(record['identity']==identity(sample,cfg,preparation_only=teacher_only) and record['method']==METHOD,'Collection source/method differs')
    class Recorded:
        def __init__(self):self.cursor=0;self.divergence=None
        def generate(self,messages):
            if self.cursor>=len(record['generation_trace']):
                self.divergence='Unexpected replay call';raise ValueError(self.divergence)
            entry=record['generation_trace'][self.cursor];self.cursor+=1
            if messages!=entry['messages']:
                self.divergence='Collection visible message differs';raise ValueError(self.divergence)
            if entry['response'] is not None:return deepcopy(entry['response'])
            failure=entry['backend_failure'];require(failure is not None,'Missing backend failure evidence')
            if failure['type']=='ContextLimitError':raise ContextLimitError(failure['input_tokens'],failure['input_limit'])
            classes={c.__name__:c for c in (ValueError,KeyError,TypeError,RuntimeError,OSError,StopIteration)}
            require(failure['base'] in classes,'Unknown backend failure type')
            # 不导入日志指定的异常类；仅重建名字、已记录参数和文本。
            cls=type(failure['type'],(classes[failure['base']],),{'__str__':lambda self:failure['message']})
            raise cls(*failure['args'])
    model=Recorded();rebuilt=collect(sample,model,model,cfg,preparation_only=teacher_only)
    require(model.divergence is None,model.divergence or 'Replay diverged')
    require(model.cursor==len(record['generation_trace']),'Unconsumed original calls')
    for key in ['status','failure','failure_stage','declaration','generation_trace']:
        require(rebuilt[key]==record[key],'Collection replay differs: '+key)
    for key in ['model_calls','repairs','input_tokens','output_tokens','input_context_overflow','output_limit_hits']:
        require(rebuilt['metrics'][key]==record['metrics'][key],'Replay metric differs: '+key)
    if record['preparation'] is not None:
        for key in ['operations','operation_chain','status','trace','evidence','failure']:
            require(rebuilt['preparation'][key]==record['preparation'][key],'Plan replay differs: '+key)
    if record['prediction'] is not None:
        for key in ['status','answer','failure','initial_messages']:
            require(rebuilt['prediction'][key]==record['prediction'][key],'QA replay differs: '+key)
    return {'passed':True,'calls_replayed':model.cursor,'new_generation':False,'semantic_approved':False}
