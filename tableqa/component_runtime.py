"""独立候选运行闭环；默认管线不导入，CPU测试使用明确的ReplayModel。"""
from copy import deepcopy
import json
from time import perf_counter

from .component_chain import run_component_chain
from .component_messages import plan_messages, qa_messages, method_spec
from .component_feedback import repair_messages, VERSION as FEEDBACK_VERSION
from .core import TableState, ExecutionError
from .data import digest
from .models import ContextLimitError, ReplayModel
from .representation import finish_metrics
from .row_abstracts import CallLedger, validate_answer


def strict_object(text):
    """拒绝重复键、NaN/Inf和尾随文本，不能悄悄覆盖模型参数。"""
    def pairs(items):
        result={}
        for key,value in items:
            if key in result:raise ExecutionError(f'Duplicate JSON key: {key}')
            result[key]=value
        return result
    def constant(value):
        raise ExecutionError(f'Nonfinite JSON constant: {value}')
    if not isinstance(text,str) or len(text)>65536:
        raise ExecutionError('Expected bounded JSON text')
    value=json.loads(text,object_pairs_hook=pairs,parse_constant=constant)
    if not isinstance(value,dict):raise ExecutionError('Expected JSON object')
    json.dumps(value,allow_nan=False)
    return value


def predict_component_candidate(sample, teacher, answer_model, *, tokenizers=None, plan_variant='component', initial_repairs=0):
    """32B规划/3B回答候选接口；全题共享一次修复，失败保留，不自动回退。

    传入后端不代表已授权模型实验。CPU闭环测试必须使用ReplayModel，
    真实GPU运行仍需单独冻结模型、解码、输入/输出token预算与用户范围。
    """
    if type(initial_repairs) is not int or initial_repairs not in (0,1):
        raise ValueError('Initial shared repair use must be integer zero or one')
    if sample.get('task')!='freeform':
        raise ValueError('Initial component runtime is restricted to freeform QA')
    if plan_variant not in ('component','row_structure','r2_compatible','r2_component','r2_mixed','r2_policy','r2_policy_context','r2_scope_contract'):
        raise ValueError('Unknown explicit plan variant')
    selected_method=method_spec()
    if plan_variant=='row_structure':
        from .row_structure import plan_messages as row_messages,method_spec as row_spec
        selected_method=row_spec()
    if plan_variant=='r2_compatible':
        from .r2_messages import plan_messages as r2_plan,qa_messages as r2_qa,method_spec as r2_spec,checked_operations
        selected_method=r2_spec()
    if plan_variant=='r2_component':
        from .r2_component_messages import plan_messages as r2_component_plan,qa_messages as r2_component_qa,method_spec as r2_component_spec
        selected_method=r2_component_spec()
    if plan_variant=='r2_mixed':
        from .r2_mixed_messages import plan_messages as mixed_plan,qa_messages as mixed_qa,method_spec as mixed_spec
        selected_method=mixed_spec()
    if plan_variant in ('r2_policy','r2_policy_context'):
        from . import r2_policy_messages as policy_messages
        policy_view='source_rows' if plan_variant=='r2_policy_context' else 'result_only'
        selected_method=policy_messages.method_spec(policy_view)
    if plan_variant=='r2_scope_contract':
        from . import scope_contract
        selected_method=scope_contract.method_spec()
    started=perf_counter();ledger=CallLedger(teacher)
    ledger.metrics['repairs']=initial_repairs
    operations=[];execution_trace=[];answer=None;failure=None;status='failed';budget_checks=[];plan_audit=None

    def preflight(messages, phase, model):
        tokenizer=(tokenizers or {}).get(phase,getattr(model,'tokenizer',None))
        if tokenizer is None:
            if not isinstance(model,ReplayModel):
                raise ValueError('Real backend requires an explicit stage tokenizer')
            budget_checks.append({'phase':phase,'input_tokens':None,'scope':'unbudgeted CPU replay only'})
            return
        if not isinstance(model,ReplayModel) and getattr(model,'max_new_tokens',None)!=512:
            raise ValueError('Candidate backend must enforce 512 generated tokens')
        tokens=tokenizer.apply_chat_template(messages,tokenize=True,add_generation_prompt=True)
        size=len(tokens)
        budget_checks.append({'phase':phase,'input_tokens':size,'input_budget':3584,'permitted':size<=3584})
        if size>3584:raise ContextLimitError(size,3584)

    def validated(messages, phase, model, validator):
        ledger.model=model
        initial=deepcopy(messages)
        while True:
            # 首轮和修复均在后端调用前检查；超限不消耗新生成调用，不再修复超限本身。
            preflight(messages,phase,model)
            response,entry=ledger.call(messages,phase)
            before=perf_counter()
            try:
                value=validator(strict_object(response['text']))
                entry['accepted']=True
                return value
            except (ExecutionError,ValueError,KeyError,TypeError) as exc:
                entry['error']=f'{type(exc).__name__}: {exc}'
                if ledger.metrics['repairs']>=1:raise
                ledger.metrics['repairs']+=1
                messages=repair_messages(initial,exc)
            finally:
                ledger.metrics['verify_seconds']+=perf_counter()-before

    def prepare(value):
        if set(value)!={'operations'}:raise ExecutionError('Expected exactly operations')
        if plan_variant=='r2_compatible':checked_operations(value['operations'])
        before=perf_counter()
        try:
            schema=('mixed-v2' if plan_variant in ('r2_policy','r2_policy_context','r2_scope_contract') else
                    'mixed-v1' if plan_variant=='r2_mixed' else 'v1')
            _,trace=run_component_chain(TableState.from_table(sample['table']),value['operations'],component_schema=schema)
        finally:
            ledger.metrics['execute_seconds']+=perf_counter()-before
        return deepcopy(value['operations']),trace

    try:
        if plan_variant=='row_structure':initial,plan_audit=row_messages(sample)
        elif plan_variant=='r2_compatible':initial=r2_plan(sample)
        elif plan_variant=='r2_component':initial=r2_component_plan(sample)
        elif plan_variant=='r2_mixed':initial=mixed_plan(sample)
        elif plan_variant in ('r2_policy','r2_policy_context'):initial=policy_messages.plan_messages(sample,policy_view)
        elif plan_variant=='r2_scope_contract':initial=scope_contract.plan_messages(sample)
        else:initial=plan_messages(sample)
        operations,execution_trace=validated(initial,'plan',teacher,prepare)
        before=perf_counter()
        if plan_variant=='r2_compatible':messages,replayed=r2_qa(sample,operations)
        elif plan_variant=='r2_component':messages,replayed=r2_component_qa(sample,operations)
        elif plan_variant=='r2_mixed':messages,replayed=mixed_qa(sample,operations)
        elif plan_variant in ('r2_policy','r2_policy_context'):messages,replayed=policy_messages.qa_messages(sample,operations,policy_view)
        elif plan_variant=='r2_scope_contract':messages,replayed=scope_contract.qa_messages(sample,operations)
        else:messages,replayed=qa_messages(sample,operations)
        ledger.metrics['execute_seconds']+=perf_counter()-before
        if replayed!=execution_trace:raise ExecutionError('QA source replay differs from accepted plan')
        answer=validated(messages,'qa',answer_model,lambda v:validate_answer(v,'freeform'))
        status='ok'
    except (ExecutionError,ValueError,KeyError,TypeError,StopIteration,RuntimeError,OSError) as exc:
        failure={'type':type(exc).__name__,'message':str(exc)}
        if isinstance(exc,ContextLimitError):
            ledger.metrics['input_context_overflow']+=1
            failure.update(input_tokens=exc.tokens,input_budget=exc.limit)
    return {'id':sample['id'],'dataset':sample['dataset'],'sample_hash':digest(sample),
            'method':selected_method,'feedback_version':FEEDBACK_VERSION,
            'plan_variant':plan_variant,'plan_source_audit':plan_audit,
            'status':status,'answer':answer,'failure':failure,
            'operations':operations,'execution_trace':execution_trace,
            'budget_checks':budget_checks,
            'generation_trace':ledger.trace,'metrics':finish_metrics(ledger,started),
            'training_approved':False,'semantic_correctness':'not_proven'}
