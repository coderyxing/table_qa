"""角色声明→四类准备→原QA提示的独立验证题入口，单题共享一次修复。

正常三次调用，修复后最多四次；声明的机械一致性不证明题意语义正确。
不改默认32B+3B、不生成模型摘要、不按参考选择路径，不自动批准训练。
"""
from copy import deepcopy
from dataclasses import asdict
import json
from time import perf_counter

from .accuracy_repair import qa_messages, transform_plan
from .condition_roles import run_role_preparation, verify_role_qa
from .contracts import ContractError
from .core import ExecutionError, TableState
from .data import digest
from .inference import public, context, system_prompt
from .models import ContextLimitError
from .operation_language import FOUR_TYPES, decode_operations
from .representation import finish_metrics, failure_record
from . import role_declarations
from .role_declarations import strict_object
from .row_abstracts import CallLedger, source_rows, validate_answer

METHOD='role-condition-verification-pipeline-v1'
COMPACT_METHOD='role-condition-compact-verification-pipeline-v1'


def declaration_api(protocol):
    """显式选择协议；原入口默认身份、消息和执行语义保持不变。"""
    if protocol=='expanded':return role_declarations,METHOD
    if protocol=='compact_ranges':
        from . import compact_role_declarations
        return compact_role_declarations,COMPACT_METHOD
    if protocol=='explicit_scope_schema_v2':
        from . import role_scope_schema_v2
        return role_scope_schema_v2,role_scope_schema_v2.PIPELINE_METHOD
    if protocol=='explicit_scope_schema':
        from . import role_scope_schema
        return role_scope_schema,role_scope_schema.PIPELINE_METHOD
    if protocol=='derived_scopes':
        from . import role_scope_declarations
        return role_scope_declarations,role_scope_declarations.PIPELINE_METHOD
    raise ValueError('Unknown role declaration protocol')


def identity(sample,cfg,*,declaration_protocol='expanded'):
    api,method=declaration_api(declaration_protocol)
    if (sample['task']!='verification' or cfg.operation_protocol!=FOUR_TYPES or cfg.mode!='A4' or
            cfg.max_repairs not in (0,1) or not 1<=cfg.max_operations<=8 or
            cfg.typed_quantities or cfg.semantic_extract or cfg.tool_demonstrations or not cfg.evidence):
        raise ValueError('Explicit complete four-type verification with evidence and <=1 repair required')
    return {'method':method,'declaration_method':api.METHOD,'public_source':digest(public(sample)),
            'settings':asdict(cfg),'model_summaries':False,'call_cap':3+cfg.max_repairs,
            'declaration_binding':api.request(sample)['binding'],'representation':'template'}


def plan_messages(sample,declaration,cfg,*,declaration_protocol='expanded'):
    state=TableState.from_table(sample['table'])
    messages=[{'role':'system','content':system_prompt('A4',operation_protocol=FOUR_TYPES)},
              {'role':'user','content':context(sample,state,[],cfg.mode,cfg.compact,cfg.evidence,cfg.max_block,
                                               operation_protocol=FOUR_TYPES)}]
    messages=transform_plan(sample,messages,'R2')
    messages[0]['content']+='\nUse the declared selection/statistic obligations. The final assertion is checked after separate QA; do not turn it into a truth-forcing filter. No descriptions or answer in this plan.'
    payload=json.loads(messages[1]['content'])
    payload['role_conditions']=deepcopy(declaration['public_conditions'])
    if declaration_protocol in {'derived_scopes','explicit_scope_schema','explicit_scope_schema_v2'}:
        payload['role_scope_inputs']=deepcopy(declaration['scope_inputs'])
        messages[0]['content']+='\ninput_from refers to independently declared source/output scopes; do not reset the current table or invent row IDs.'
    else:payload['role_domains']=deepcopy(declaration['domains'])
    messages[1]['content']=json.dumps(payload,ensure_ascii=False,allow_nan=False)
    return messages


def predict(sample,planner,qa,cfg,*,declaration_protocol='expanded'):
    api,method=declaration_api(declaration_protocol)
    spec=identity(sample,cfg,declaration_protocol=declaration_protocol);start=perf_counter();ledger=CallLedger(planner)
    if declaration_protocol in {'derived_scopes','explicit_scope_schema','explicit_scope_schema_v2'}:ledger.metrics['scope_declaration_seconds']=0.
    declaration=None;operations=[];trace=[];state=None;check=None;answer=None;failure=None;stage='declaration'
    def call(messages,phase,backend,validator):
        initial=deepcopy(messages)
        while True:
            if ledger.metrics['model_calls']>=spec['call_cap']:raise ExecutionError('ROLE_CALL_BUDGET')
            ledger.model=backend
            try:response,entry=ledger.call(messages,phase)
            except (ValueError,KeyError,TypeError,RuntimeError,OSError,StopIteration) as exc:
                ledger.trace[-1]['backend_failure']=failure_record(exc)
                ledger.trace[-1]['backend_args']=list(exc.args)
                ledger.trace[-1]['backend_base']=next(c.__name__ for c in
                    (KeyError,TypeError,StopIteration,OSError,RuntimeError,ValueError) if isinstance(exc,c))
                raise
            before=perf_counter()
            execute_before=ledger.metrics['execute_seconds']
            try:
                result=validator(response['text']);entry['accepted']=True
                return result
            except (ValueError,KeyError,TypeError) as exc:
                entry['error']=str(exc)
                if ledger.metrics['repairs']>=cfg.max_repairs:raise
                ledger.metrics['repairs']+=1
                payload=json.loads(initial[1]['content'])
                payload['repair_feedback']={'code':'ROLE_VALIDATION','detail':str(exc)[:240],'committed':False}
                messages=[initial[0],{'role':'user','content':json.dumps(payload,ensure_ascii=False,allow_nan=False)}]
            finally:
                ledger.metrics['verify_seconds']+=max(0.,perf_counter()-before-
                    (ledger.metrics['execute_seconds']-execute_before))
    try:
        req=api.request(sample)
        def declaration_value(text):
            nonlocal declaration
            before_scope=perf_counter()
            try:declaration=api.parse(sample,text,req['binding'])
            finally:
                if declaration_protocol in {'derived_scopes','explicit_scope_schema','explicit_scope_schema_v2'}:
                    # 此项为verify_seconds的子集，不应再与其相加计算总成本。
                    ledger.metrics['scope_declaration_seconds']+=perf_counter()-before_scope
            if not declaration['hard_check_eligible']:raise ContractError('ROLE_DECLARATION_UNRESOLVED')
            return declaration
        declaration=call(req['messages'],'declaration',planner,declaration_value)
        stage='plan'
        def preparation_value(text):
            value=strict_object(text)
            if set(value)!={'operations'}:raise ExecutionError('Exact operations plan required')
            candidate=decode_operations(value['operations'],FOUR_TYPES)
            if len(candidate)>cfg.max_operations:raise ExecutionError('Operation budget exceeded')
            if any(op.get('requires_feedback') for op in candidate[1:]):
                raise ExecutionError('Feedback-dependent operation must begin a new block')
            initial=TableState.from_table(sample['table'])
            execute_start=perf_counter()
            try:
                if declaration_protocol in {'derived_scopes','explicit_scope_schema','explicit_scope_schema_v2'}:
                    prepared,working,steps=api.prepare(sample,initial,candidate,declaration)
                else:
                    prepared,working,steps=run_role_preparation(initial,candidate,api.to_contract(sample,declaration),
                        domains=declaration['domains'],source_row_ids=frozenset(initial.row_ids))
            finally:ledger.metrics['execute_seconds']+=perf_counter()-execute_start
            return candidate,prepared,working,steps
        operations,state,working,trace=call(plan_messages(public(sample),declaration,cfg,
            declaration_protocol=declaration_protocol),'plan',planner,preparation_value)
        stage='qa'
        rows=source_rows(public(sample),state,operations)
        def qa_value(text):
            nonlocal check
            value=validate_answer(strict_object(text),'verification')
            execute_start=perf_counter()
            try:
                if declaration_protocol in {'derived_scopes','explicit_scope_schema','explicit_scope_schema_v2'}:check,_=api.verify(sample,state,value,working,declaration)
                else:
                    check,_=verify_role_qa(state,value,working,domains=declaration['domains'],
                                         source_row_ids=frozenset(f'r{i}' for i in range(len(sample['table']['rows']))))
            finally:ledger.metrics['execute_seconds']+=perf_counter()-execute_start
            if not check['accepted']:raise ContractError('ROLE_ASSERTION_MISMATCH: QA label disagrees with the declared executable check')
            return value
        answer=call(qa_messages(public(sample),rows,'template'),'qa',qa,qa_value)
    except (ValueError,KeyError,TypeError,RuntimeError,OSError,StopIteration) as exc:
        failure=failure_record(exc)
        ledger.metrics['input_context_overflow']+=int(isinstance(exc,ContextLimitError))
    return {'method':method,'identity':spec,'dataset':sample['dataset'],'id':sample['id'],
            'status':'failed' if failure else 'ok','answer':answer,'failure':failure,
            'failure_stage':stage if failure else None,'declaration':declaration,
            'operations':operations,'execution_trace':trace,'prepared_signature':state.signature() if state is not None else None,
            'qa_verification':check,'generation_trace':ledger.trace,'metrics':finish_metrics(ledger,start),
            'training_approved':False,'semantic_correctness':'not_proven','human_review_complete':False}


def replay(sample,record,cfg,*,declaration_protocol='expanded'):
    """重建三阶段消息/实际执行及非时间账本；失败也必须消耗对应原始事件。"""
    spec=identity(sample,cfg,declaration_protocol=declaration_protocol)
    if record['identity']!=spec or record['method']!=spec['method']:
        raise ValueError('Role pipeline source/method/settings changed')
    class Recorded:
        def __init__(self,entries):self.entries=entries;self.used=0
        def generate(self,messages):
            if self.used>=len(self.entries):raise RuntimeError('Unexpected replay call')
            entry=self.entries[self.used];self.used+=1
            if messages!=entry['messages']:raise RuntimeError('Actual role message replay differs')
            if entry['response'] is not None:return deepcopy(entry['response'])
            failure=entry['backend_failure'];name=failure['type']
            if name=='ContextLimitError':raise ContextLimitError(failure['input_tokens'],failure['input_limit'])
            bases={'ValueError':ValueError,'KeyError':KeyError,'TypeError':TypeError,'RuntimeError':RuntimeError,
                   'OSError':OSError,'StopIteration':StopIteration}
            if entry['backend_base'] not in bases:raise RuntimeError('Unsupported recorded backend base')
            # 仅重建异常的类型名/参数/文字，不导入或执行记录指定的代码。
            message=failure['message']
            error_type=type(name,(bases[entry['backend_base']],),{'__str__':lambda self:message})
            raise error_type(*entry['backend_args'])
    planner=Recorded([e for e in record['generation_trace'] if e['phase'] in ('declaration','plan')])
    qa=Recorded([e for e in record['generation_trace'] if e['phase']=='qa'])
    reconstructed=predict(sample,planner,qa,cfg,declaration_protocol=declaration_protocol)
    for field in ('status','answer','failure','failure_stage','declaration','operations','execution_trace',
                  'prepared_signature','qa_verification','generation_trace'):
        if reconstructed[field]!=record[field]:raise ValueError('Role replay differs: '+field)
    for key,value in record['metrics'].items():
        if key.endswith('_seconds'):continue
        if reconstructed['metrics'][key]!=value:raise ValueError('Role budget replay differs: '+key)
    if planner.used+qa.used!=len(record['generation_trace']):raise ValueError('Unconsumed role events')
    return {'events_replayed':planner.used+qa.used,'source_messages_execution_budget_verified':True,
            'new_model_calls':0,'semantic_correctness':'not_proven'}
