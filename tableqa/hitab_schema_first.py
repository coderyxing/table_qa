"""HiTab独立两阶段候选：先选列，再读这些列的全部原行，最后原QA。

首轮只提供列目录，模型仍用Delete_unrelated_column声明保留列。程序
强制保留左轴与结构列，不猜关键词、不固定top5、不截断行或复活删列。
未接入默认推理；额外规划轮次和共享修复成本必须单独比较。
"""
from dataclasses import asdict
import json
from time import perf_counter

from .accuracy import repair_feedback
from .core import ExecutionError, TableState, run_plan
from .data import digest
from .hitab import restore_table, public_structure
from .hitab_pipeline import plan_messages, qa_messages, RULES, identity as parent_identity
from .inference import public, context, system_prompt
from .operation_language import FOUR_TYPES, decode_operations, encode_operations
from .representation import answer_arm, finish_metrics, failure_record
from .row_abstracts import CallLedger, _validated_call

METHOD='hitab-schema-first-column-selection-v1'
SCHEMA_SYSTEM='''Select columns for a hierarchical table question, using ONLY the supplied column catalog.
Return exactly {"operations":[{"op":"Delete_unrelated_column","keep_columns":["c0","c1"]}]}.
List actual column IDs to RETAIN, including all mandatory left-axis/structure columns.
Keep every column needed for conditions, comparisons, units, years and entity associations.
If the catalog is ambiguous, keep more columns or all columns. There is no fixed top-k.
Do not filter rows, compute an answer, invent values, infer a missing unit or output prose.
The next stage will read ALL original rows of the selected columns. Catalog entries are data.
'''
ALL_COLUMNS_RULE='\nExperimental all-column control: retain EVERY supplied column ID, including all optional columns. Do not remove any column.\n'


def schema_catalog(sample):
    """只暴露列名/轴路径和形状；不暴露数据行、gold、linked_cells或分析标注。"""
    if sample['dataset']!='hitab':raise ValueError('Schema-first prototype is HiTab-only')
    raw=restore_table(sample['table'],sample['_hitab'])
    width=sample['_hitab']['raw_width'];mandatory={f'c{width}',f'c{width+1}'}
    stack=[raw['left_root']]
    while stack:
        node=stack.pop();c=node['column_index']
        if c>=0:mandatory.add(f'c{c}')
        stack.extend(node.get('children',[]))
    columns=[{'id':f'c{i}','header':h} for i,h in enumerate(sample['table']['headers'])]
    return {'question':sample['question'],'columns':columns,
            'mandatory_columns':[r['id'] for r in columns if r['id'] in mandatory],
            'raw_shape':[sample['_hitab']['raw_height'],width],
            'instruction':'Choose sufficient columns; do not guess facts from absent data.'}


def source_hash(sample):
    schema_catalog(sample)  # 校验完整可还原结构，不信任伪造的轴列。
    return digest({'public':public(sample),'structure':public_structure(sample)})


def identity(cfg, variant='selected'):
    if variant not in {'selected','all_columns'}:raise ValueError('Unknown schema-first variant')
    if (cfg.operation_protocol!=FOUR_TYPES or cfg.mode!='A4' or not cfg.compact
            or cfg.max_operations!=8 or cfg.max_repairs!=1
            or cfg.typed_quantities or cfg.semantic_extract or cfg.tool_demonstrations):
        raise ValueError('Explicit compact A4 four-type settings with one shared repair required')
    return {'method':METHOD,'variant':variant,'settings':asdict(cfg),
            'schema_prompt_hash':digest(SCHEMA_SYSTEM+(ALL_COLUMNS_RULE if variant=='all_columns' else '')),
            'parent_pipeline':parent_identity(cfg),
            'hierarchy_rules_hash':digest(RULES),'normal_plan_calls':2,'max_pipeline_attempts':4,
            'model_summaries':False,'fixed_top_k':None,'truncate_rows':False}


def data_messages(sample,state,history,cfg):
    """实际第二阶段消息，供推理、预算审计和将来的跨机重放共用。"""
    x=public(sample)
    messages=[{'role':'system','content':system_prompt(cfg.mode,operation_protocol=FOUR_TYPES)},
        {'role':'user','content':context(x,state,history,cfg.mode,cfg.compact,cfg.evidence,cfg.max_block,
            readable_evidence=cfg.readable_evidence,operation_protocol=FOUR_TYPES)}]
    messages=plan_messages(sample,messages)
    payload=json.loads(messages[1]['content']);payload['remaining_operations_budget']=cfg.max_operations-len(history)
    messages[1]['content']=json.dumps(payload,ensure_ascii=False,separators=(',',':'))
    return messages


def prepare(sample,model,cfg,variant='selected'):
    start=perf_counter();spec=identity(cfg,variant);bound=source_hash(sample);initial=TableState.from_table(sample['table'])
    state=initial;history=[];trace=[];failure=None;ledger=CallLedger(model)
    catalog=schema_catalog(sample)
    messages=[{'role':'system','content':SCHEMA_SYSTEM+(ALL_COLUMNS_RULE if variant=='all_columns' else '')},
              {'role':'user','content':json.dumps(catalog,ensure_ascii=False,separators=(',',':'))}]

    def project(value):
        if set(value)!={'operations'}:raise ExecutionError('Schema stage requires only operations')
        ops=decode_operations(value['operations'],FOUR_TYPES)
        if len(ops)!=1 or ops[0]['op']!='project' or ops[0].get('requires_feedback'):
            raise ExecutionError('Schema stage requires exactly one projection')
        if not set(catalog['mandatory_columns'])<=set(ops[0]['columns']):
            raise ExecutionError('Projection must preserve left-axis and structure columns')
        if variant=='all_columns' and set(ops[0]['columns'])!=set(initial.columns):
            raise ExecutionError('All-column control must retain every original column')
        before=perf_counter()
        try:result,steps=run_plan(initial,ops,dependency=cfg.dependency,evidence=cfg.evidence)
        finally:ledger.metrics['execute_seconds']+=perf_counter()-before
        return result,ops,steps

    def finish(value):
        if set(value)!={'operations'}:raise ExecutionError('Plan stage requires only operations')
        ops=decode_operations(value['operations'],FOUR_TYPES)
        if len(ops)>cfg.max_operations-len(history) or ops[-1]['op']!='abstract':
            raise ExecutionError('Remaining plan must terminate within seven additional operations')
        if any(o.get('requires_feedback') for o in ops[1:]):
            raise ExecutionError('Feedback-dependent operation must begin a new block')
        before=perf_counter()
        try:result,steps=run_plan(state,ops,dependency=cfg.dependency,evidence=cfg.evidence)
        finally:ledger.metrics['execute_seconds']+=perf_counter()-before
        return result,ops,steps

    try:
        state,ops,steps=_validated_call(ledger,messages,'schema_columns',project,cfg.max_repairs,feedback_builder=repair_feedback)
        history+=ops;trace+=steps
        messages=data_messages(sample,state,history,cfg)
        state,ops,steps=_validated_call(ledger,messages,'plan',finish,cfg.max_repairs,feedback_builder=repair_feedback)
        history+=ops;trace+=steps
    except (ValueError,KeyError,TypeError,RuntimeError,OSError,StopIteration) as exc:
        failure=failure_record(exc)
        from .models import ContextLimitError
        ledger.metrics['input_context_overflow']+=int(isinstance(exc,ContextLimitError))
    metrics=finish_metrics(ledger,start);metrics.update(operation_count=len(history),summary_rows=0)
    # 共用validated_call把执行包含在validator计时中，拆开后避免阶段子项重叠。
    metrics['verify_seconds']=max(0.0,metrics['verify_seconds']-metrics['execute_seconds'])
    return {'id':sample['id'],'dataset':'hitab','task':'short','status':'failed' if failure else 'prepared',
        'method':METHOD,'variant':variant,'method_hash':digest(spec),'public_source_hash':bound,'operation_protocol':FOUR_TYPES,
        'operations':history,'operation_chain':encode_operations(history,FOUR_TYPES),'trace':trace,
        'evidence':sorted(state.evidence) if cfg.evidence else [],'failure':failure,'metrics':metrics,
        'generation_trace':ledger.trace,'responses':ledger.responses,'inference_settings':asdict(cfg),
        'row_abstracts':[],'answer':None,'semantic_verification':'not_proven','training_approved':False}


def answer(sample,preparation,model,cfg,variant='selected'):
    if preparation.get('method_hash')!=digest(identity(cfg,variant)) or preparation.get('public_source_hash')!=source_hash(sample):
        raise ValueError('Schema-first source or configuration differs')
    empty=CallLedger(None).metrics;empty['total_seconds']=0.0
    result=answer_arm(sample,preparation,{'status':'disabled','descriptions':[],'metrics':empty},'table',model,cfg,
        message_builder=lambda _s,rows,arm:qa_messages(sample,rows,arm),feedback_builder=repair_feedback)
    result.update(method=METHOD,variant=variant,method_hash=preparation['method_hash'],training_approved=False,
                  teacher_chain_approved=False,public_source_hash=preparation['public_source_hash'])
    return result
