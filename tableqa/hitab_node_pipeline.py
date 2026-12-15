"""显式HiTab两阶段候选：模型先读列/左轴目录，再读当前原行，最后原QA。

catalog_only与nodes共用公开目录；前者只能先选列，后者可在原
Select_key_rows中声明精确左轴节点。全题共享一次修复，无默认接入。
"""
from dataclasses import asdict
from time import perf_counter
import json

from .accuracy import repair_feedback
from .accuracy_repair import transform_plan
from .core import ExecutionError,TableState,run_plan
from .data import digest
from .hitab import restore_table,public_structure
from .hitab_pipeline import RULES,qa_messages
from .hitab_schema_first import schema_catalog,source_hash,identity as parent_identity
from .hitab_serialization import compact_payload,dump
from .hitab_node_protocol import PROTOCOL,NODE_SCHEMA,decode_chain,encode_chain,run_chain
from .inference import public,context,system_prompt
from .operation_language import FOUR_TYPES,decode_operations,encode_operations
from .representation import finish_metrics,failure_record,combined_metrics
from .row_abstracts import CallLedger,_validated_call,source_rows,validate_answer
from .models import ContextLimitError

METHOD='hitab-column-left-node-two-stage-v2'
VARIANTS=('catalog_only','nodes')
SCHEMA_COMMON='''Read the supplied column and original LEFT-axis node catalogs for the question.
Return exactly one JSON object. The FIRST operation uses this field schema:
{"operations":[{"op":"Delete_unrelated_column","keep_columns":["c0","c1"]}]}
These IDs illustrate syntax only; use actual supplied IDs and include ALL mandatory
columns. The column list is named keep_columns, not columns.
Retain all mandatory left-axis and structure columns and every metric/comparison
column needed. No fixed top-k. If ambiguous, keep more or all columns.
Only row-header labels are supplied: numeric measure cells have NOT been seen.
Do not guess extrema, counts, rankings, missing values or a final answer from labels.
The next stage will read ALL current original rows and selected columns.
Catalog nodes are [original_cell, original_value, parent_index]; -1 means root.
parent_index is a zero-based index in left_nodes. Repeated cell occurrences remain
separate, so parent links never merge different original branches.
Repeated labels need original coordinates and their parent context.
'''
CATALOG_ONLY_RULE='Return ONLY the first column projection. Do not select rows in this stage.'
NODE_RULE='''After the projection you MAY include ONE Select_key_rows left_nodes operation
for explicit question conditions that can be resolved from row-header paths alone.
Omit it if alternatives across branches or unseen numeric values are needed; then
retain sufficient rows for the next stage. Never equate a selected parent row with
a leaf observation. Do not use any other row filter or request QA in this stage.
'''


def node_catalog(sample):
    """目录只含原表公开列/左轴标签，不传参考、linked_cells或数值数据行。"""
    payload=schema_catalog(sample)
    raw=restore_table(sample['table'],sample['_hitab']);nodes=[]
    # 每次树节点出现各占一项，不能按相同cell合并父边后制造不存在的路径。
    stack=[(n,-1) for n in reversed(raw['left_root'].get('children',[]))]
    while stack:
        node,parent=stack.pop();r,c=node['row_index'],node['column_index'];index=len(nodes)
        nodes.append([f'r{r}:c{c}',raw['texts'][r][c],parent])
        stack.extend((child,index) for child in reversed(node.get('children',[])))
    payload['left_nodes']=nodes
    payload['instruction']='Choose sufficient columns; optional exact ancestor conditions only in the explicit nodes variant.'
    return payload


def identity(cfg,variant):
    if variant not in VARIANTS:raise ValueError('Unknown node-pipeline variant')
    parent=parent_identity(cfg)
    if cfg.readable_evidence or not cfg.dependency or not cfg.evidence:
        raise ValueError('Fixed dependency/evidence tracking without removed-cell readback required')
    return {'method':METHOD,'variant':variant,'parent':parent,'protocol':PROTOCOL if variant=='nodes' else FOUR_TYPES,
        'schema_hash':digest(SCHEMA_COMMON+(NODE_RULE+NODE_SCHEMA if variant=='nodes' else CATALOG_ONLY_RULE)),
        'data_rule_hash':digest([RULES,NODE_SCHEMA if variant=='nodes' else '']),
        'catalog_encoding':'left-occurrences-parent-index-v1','normal_plan_calls':2,'max_pipeline_attempts':4,
        'model_summaries':False,'truncate_rows':False,'settings':asdict(cfg)}


def decode(operations,variant):
    return decode_chain(operations) if variant=='nodes' else decode_operations(operations,FOUR_TYPES)


def encode(operations,variant):
    return encode_chain(operations) if variant=='nodes' else encode_operations(operations,FOUR_TYPES)


def execute(sample,state,operations,cfg,variant):
    if variant=='nodes':return run_chain(sample,state,operations,dependency=cfg.dependency,evidence=cfg.evidence)
    return run_plan(state,decode_operations(operations,FOUR_TYPES),dependency=cfg.dependency,evidence=cfg.evidence)


def data_messages(sample,state,history,cfg,variant):
    """用新协议重放真实前缀；不把新节点历史交给旧HiTab反解析器。"""
    replay,_=execute(sample,TableState.from_table(sample['table']),encode(history,variant),cfg,variant)
    if replay.signature()!=state.signature():raise ExecutionError('Current prefix differs from real replay')
    x=public(sample)
    messages=[{'role':'system','content':system_prompt(cfg.mode,operation_protocol=FOUR_TYPES)},
        {'role':'user','content':context(x,state,[],cfg.mode,cfg.compact,cfg.evidence,cfg.max_block,
            readable_evidence=False,operation_protocol=FOUR_TYPES)}]
    messages=transform_plan(x,messages,'R2');payload=json.loads(messages[1]['content'])
    payload['history']=encode(history,variant)
    payload['prompt_version']='tableqa-'+(PROTOCOL if variant=='nodes' else FOUR_TYPES)
    remaining=cfg.max_operations-len(history);payload['remaining_operations_budget']=remaining
    payload['instruction']=f'Return the remaining plan of at most {remaining} operations; end with Generate_key_rows_abstract.'
    rows=source_rows(x,state,history);payload['hierarchical_structure']=public_structure(sample,rows)
    messages[0]['content']+='\n'+RULES+('\n'+NODE_SCHEMA if variant=='nodes' else '')
    messages[1]['content']=dump(compact_payload(payload,sample['_hitab']['raw_width']))
    return messages


def prepare(sample,model,cfg,variant='nodes'):
    start=perf_counter();spec=identity(cfg,variant);bound=source_hash(sample)
    if sample.get('task')!='short':raise ValueError('HiTab short-answer task required')
    initial=TableState.from_table(sample['table']);state=initial;history=[];trace=[];failure=None
    ledger=CallLedger(model);catalog=node_catalog(sample)
    messages=[{'role':'system','content':SCHEMA_COMMON+(NODE_RULE+NODE_SCHEMA if variant=='nodes' else CATALOG_ONLY_RULE)},
        {'role':'user','content':dump(catalog)}]
    ledger.metrics['preprocess_seconds']=perf_counter()-start

    def checked(value,first):
        if not isinstance(value,dict) or set(value)!={'operations'}:raise ExecutionError('Exactly operations required')
        ops=decode(value['operations'],variant)
        if first:
            limit=2 if variant=='nodes' else 1
            if (not 1<=len(ops)<=limit or ops[0]['op']!='project' or ops[0].get('requires_feedback')
                    or (len(ops)>1 and ops[1]['op']!='hitab_left_nodes')):
                raise ExecutionError('Catalog stage requires projection and optional explicit left nodes only')
            if not set(catalog['mandatory_columns'])<=set(ops[0]['columns']):
                raise ExecutionError('Preserve mandatory original left-axis and structure columns')
        elif len(ops)>cfg.max_operations-len(history) or ops[-1]['op']!='abstract':
            raise ExecutionError('Remaining operation budget or QA handoff violated')
        if any(o.get('requires_feedback') for o in ops[1:]):raise ExecutionError('Feedback step must begin a block')
        before=perf_counter()
        try:result,steps=execute(sample,initial if first else state,value['operations'],cfg,variant)
        finally:ledger.metrics['execute_seconds']+=perf_counter()-before
        return result,ops,steps

    try:
        state,ops,steps=_validated_call(ledger,messages,'schema_columns',lambda v:checked(v,True),cfg.max_repairs,feedback_builder=repair_feedback)
        history+=ops;trace+=steps
        before=perf_counter();messages=data_messages(sample,state,history,cfg,variant)
        ledger.metrics['preprocess_seconds']+=perf_counter()-before
        state,ops,steps=_validated_call(ledger,messages,'plan',lambda v:checked(v,False),cfg.max_repairs,feedback_builder=repair_feedback)
        history+=ops;trace+=steps
    except (ValueError,KeyError,TypeError,RuntimeError,OSError,StopIteration) as exc:
        failure=failure_record(exc);ledger.metrics['input_context_overflow']+=int(isinstance(exc,ContextLimitError))
    metrics=finish_metrics(ledger,start);metrics.update(operation_count=len(history),summary_rows=0)
    metrics['verify_seconds']=max(0.,metrics['verify_seconds']-metrics['execute_seconds'])
    return {'dataset':'hitab','id':sample['id'],'task':'short','status':'failed' if failure else 'prepared',
        'method':METHOD,'variant':variant,'method_hash':digest(spec),'public_source_hash':bound,
        'operation_protocol':spec['protocol'],'operations':history,'operation_chain':encode(history,variant) if history else [],
        'trace':trace,'state_signature':state.signature(),'evidence':sorted(state.evidence),
        'failure':failure,'metrics':metrics,'generation_trace':ledger.trace,'responses':ledger.responses,
        'inference_settings':asdict(cfg),'row_abstracts':[],'answer':None,'training_approved':False,
        'semantic_verification':'not_proven'}


def restored_rows(sample,preparation,cfg,variant):
    """重放新协议的完整终态；缓存rows/trace/签名不能替代真实执行。"""
    if preparation['status']!='prepared':raise ExecutionError('Common preparation did not finish')
    spec=identity(cfg,variant)
    if (preparation.get('method_hash')!=digest(spec) or preparation.get('public_source_hash')!=source_hash(sample)
            or preparation.get('operation_protocol')!=spec['protocol']):
        raise ExecutionError('Preparation binding differs')
    entries=preparation['generation_trace'];repairs=preparation['metrics']['repairs']
    if (type(repairs) is not int or not 0<=repairs<=cfg.max_repairs or len(entries)!=2+repairs
            or preparation['metrics']['model_calls']!=len(entries)
            or any(e['response'] is None for e in entries)
            or sum(e['accepted'] is True for e in entries)!=2
            or [e['phase'] for e in entries if e['accepted']]!=['schema_columns','plan']):
        raise ExecutionError('Prepared repair/call ledger differs; QA budget cannot be reset')
    operations=preparation['operation_chain'];atomic=decode(operations,variant)
    if atomic!=preparation['operations'] or len(atomic)>cfg.max_operations:
        raise ExecutionError('Public and executed chains differ')
    state,trace=execute(sample,TableState.from_table(sample['table']),operations,cfg,variant)
    if (not state.abstracts_ready or state.answered or state.signature()!=preparation['state_signature']
            or trace!=preparation['trace'] or sorted(state.evidence)!=preparation['evidence']):
        raise ExecutionError('Prepared state, trace, evidence or boundary differs from replay')
    return source_rows(public(sample),state,atomic)


def answer(sample,preparation,model,cfg,variant='nodes'):
    spec=identity(cfg,variant)
    if (preparation.get('method_hash')!=digest(spec) or preparation.get('public_source_hash')!=source_hash(sample)
            or preparation.get('operation_protocol')!=spec['protocol']):
        raise ValueError('Node pipeline source, method or protocol differs')
    start=perf_counter();ledger=CallLedger(model);value=failure=messages=None;stage='preparation'
    try:
        rows=restored_rows(sample,preparation,cfg,variant)
        stage='qa';messages=qa_messages(sample,rows,'table')
        value=_validated_call(ledger,messages,'qa',lambda v:validate_answer(v,'short'),
            cfg.max_repairs-preparation['metrics']['repairs'],feedback_builder=repair_feedback)
    except (ValueError,KeyError,TypeError,RuntimeError,OSError,StopIteration) as exc:
        failure=failure_record(exc);ledger.metrics['input_context_overflow']+=int(isinstance(exc,ContextLimitError))
    metrics=combined_metrics(preparation,{},finish_metrics(ledger,start),'table')
    return {'dataset':'hitab','id':sample['id'],'task':'short','study':METHOD,'method':METHOD,'variant':variant,
        'method_hash':digest(spec),'public_source_hash':preparation['public_source_hash'],'operation_protocol':spec['protocol'],
        'arm':'table','status':'failed' if failure else 'ok','answer':value,'failure':failure,
        'failure_stage':stage if failure else None,'upstream_failure':preparation.get('failure') if failure and stage=='preparation' else None,
        'metrics':metrics,'generation_trace':ledger.trace,'initial_messages':messages,
        'common_preparation_hash':digest(preparation),'summary_hash':None,'model_summary_enabled':False,
        'teacher_chain_approved':False,'training_approved':False}
