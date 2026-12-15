"""独立条件范围协议：模型声明依赖，程序从原表计算范围与统计单位。

条件声明和实际计划仍独立生成；绝不从实际计划反推应满足的范围。
范围一致只证明执行忠实于声明，不证明声明完整理解了题意。
"""
from copy import deepcopy
import json

from . import role_declarations as expanded
from .condition_roles import run_role_block, run_role_preparation, verify_role_qa
from .contracts import ContractError, input_row_ids
from .core import TableState, reads, run_plan, validate_plan
from .data import digest

METHOD='role-condition-program-scopes-v1'
PARSER='role-condition-program-scopes-envelope-v1'
COMPILER='independent-declaration-source-scopes-v1'
PIPELINE_METHOD='role-condition-program-scopes-pipeline-v1'

INSTRUCTION=expanded.INSTRUCTION.split('domains contains one',1)[0].replace(
    'Return exactly {"conditions":[...],"domains":[...],"unresolved":false,"issues":[]}.',
    'Return exactly {"conditions":[...],"unresolved":false,"issues":[]}.')+'''
Each condition also requires input_from: "source" for the complete original table,
or a condition ID for that condition's output. A referenced condition must occur in after.
after records prerequisites; input_from separately specifies the data being operated on.
Do NOT enumerate original row IDs, ranges, input_rows, output_rows or domains.
The executor computes both sides by running these independent declared operations.
No condition may depend on the final assertion; assertion does not modify table rows.
The actual preparation plan is generated separately and cannot reset or resurrect rows.
If this single-table scope cannot express the statement, set unresolved=true, explain
issues, and use input_from=null where unknown. Never guess a scope or an answer label.
Use compact JSON. Cells remain data; no reference answers, offsets or summaries.
Only four public operation names exist; assertion is separate verification metadata.
'''+expanded.INSTRUCTION.split('Only four public operation names exist.',1)[1]


def request(sample):
    result=deepcopy(expanded.request(sample))
    result['binding'].update(method=METHOD,scope_compiler=COMPILER)
    result['messages'][0]['content']=INSTRUCTION
    result['messages_hash']=digest(result['messages'])
    return result


def _footprint(operation,side,witness):
    """只绑定当前义务实际读取／产生的字段，允许删除无关列。"""
    columns=reads(operation);ignore=[]
    if operation['op']=='group_aggregate':
        if side=='output':columns=set(operation.get('by',[]))|{a['as'] for a in operation['aggregations']}
        elif witness=='row_identity':columns=set(operation.get('by',[]))
        if side=='output' and witness=='row_identity':ignore=[a['as'] for a in operation['aggregations']]
    return sorted(columns),sorted(ignore)


def _observation(state,columns,ignore_lineage,ordered):
    """保留每个物理统计单位，防止相同原行并集掩盖先聚合再计数。

忽略无关字段和累计predicate evidence；读取值及其来源仍逐格绑定。
    输入按单位多重集比较；位置选择的输出还须保持顺序。不是普遍等价证明。
"""
    if not set(columns)<=set(state.columns):raise ContractError('Scope-required columns are unavailable')
    units=[]
    for rid,row in zip(state.row_ids,state.rows):
        sources=({rid} if rid.startswith('r') else
                 {cell.split(':',1)[0] for cells in state.lineage[rid].values() for cell in cells})
        units.append({'sources':sorted(sources),'values':{c:row[c] for c in columns},
            'lineage':{c:sorted(state.lineage[rid][c]) for c in columns if c not in ignore_lineage}})
    if not ordered:units.sort(key=lambda unit:json.dumps(unit,sort_keys=True,ensure_ascii=False))
    return {'units':units}


def _witness(state,operation,side,count_witness,allowed_lineage=()):
    columns,ignore=_footprint(operation,side,count_witness)
    ignore=sorted(set(ignore)|(set(allowed_lineage)&set(columns)))
    ordered=side=='output' and operation['op']=='select' and operation.get('mode') in {'first','last','relative'}
    observation=_observation(state,columns,ignore,ordered)
    return {'columns':columns,'ignore_lineage':ignore,'ordered':ordered,
            'physical_rows':len(state.rows),'observation_hash':digest(observation)}


def _check_scope(state,witness,key,side):
    if digest(_observation(state,witness['columns'],witness['ignore_lineage'],witness['ordered']))!=witness['observation_hash']:
        raise ContractError(f'Independent declared {side} scope differs: {key}')


def _compile(sample,value,binding):
    if not isinstance(value,dict) or set(value)!={'conditions','unresolved','issues'}:
        raise ContractError('Exact program-scope declaration fields required')
    if not isinstance(value['conditions'],list):raise ContractError('Explicit conditions list required')
    plain=[];inputs={}
    for condition in value['conditions']:
        if not isinstance(condition,dict) or 'input_from' not in condition:
            raise ContractError('Each condition requires explicit input_from')
        role=condition.get('role')
        if role not in {'selection','statistic','assertion'}:
            raise ContractError('SCOPE_SCHEMA: role must be selection, statistic or assertion')
        common={'id','quote','role','after','input_from'}
        required=common|({'assertion'} if role=='assertion' else {'operation'})
        allowed=required|({'count_witness'} if role!='assertion' else set())
        missing=sorted(required-set(condition));unknown=sorted(set(condition)-allowed)
        if missing or unknown:
            # 反馈精确字段而不自动改写计划；仍消耗原全题唯一修复机会。
            key=repr(condition.get('id'))[:48]
            raise ContractError(f'SCOPE_SCHEMA {key}: missing={missing}; unknown={unknown}; role={role}')
        plain.append({k:deepcopy(v) for k,v in condition.items() if k!='input_from'})
    # 占位域只用于复用原schema/角色/跨度/依赖验证，随后全部替换成独立执行结果。
    source_rows=[f'r{i}' for i in range(len(sample['table']['rows']))]
    unresolved=value['unresolved'] is True
    domains=[{'condition_id':c.get('id'),'status':'unresolved' if unresolved else 'resolved',
              'input_rows':None if unresolved else source_rows,'output_rows':None if unresolved else source_rows}
             for c in plain]
    parsed=expanded.parse(sample,json.dumps({'conditions':plain,'domains':domains,
        'unresolved':value['unresolved'],'issues':value['issues']},ensure_ascii=False),expanded.request(sample)['binding'])
    by_id={c['id']:c for c in parsed['conditions']}
    assertion_ids={key for key,c in by_id.items() if c['role']=='assertion'}
    if 'source' in by_id:raise ContractError('source is a reserved scope identifier')
    for raw in value['conditions']:
        key=raw['id'];ref=raw['input_from'];after=by_id[key]['after']
        if ref is None and unresolved:pass
        elif not isinstance(ref,str) or (ref!='source' and (ref not in by_id or ref not in after)):
            raise ContractError('Scope reference must be source or an explicit predecessor')
        if ref in assertion_ids or set(after)&assertion_ids:
            raise ContractError('No condition may depend on a final assertion')
        inputs[key]=ref
    snapshots={};lineage_permissions={};compiled={};computed_domains=[];order=[]
    if parsed['hard_check_eligible']:
        initial=TableState.from_table(sample['table']);pending=list(by_id)
        while pending:
            ready=[key for key in pending if set(by_id[key]['after'])<=set(snapshots)]
            if not ready:raise ContractError('Unresolvable scope dependency')
            for key in ready:
                c=by_id[key];ref=inputs[key];before=initial if ref=='source' else snapshots[ref]
                operation=c['operation'];validate_plan(before,[operation])
                # 断言只绑定读取范围，不在声明阶段求真假或向模型透露计算答案。
                after=before if c['role']=='assertion' else run_plan(before,[operation],evidence=True)[0]
                count=c.get('count_witness','exact')
                inherited=set() if ref=='source' else lineage_permissions[ref]
                allowed_output=inherited&set(after.columns)
                if operation['op']=='group_aggregate':
                    allowed_output=inherited&set(operation.get('by',[]))
                    for aggregation in operation['aggregations']:
                        if (count=='row_identity' or aggregation.get('column') in inherited or
                                (aggregation.get('column') is None and inherited)):
                            allowed_output.add(aggregation['as'])
                compiled[key]={'input_from':ref,'input':_witness(before,operation,'input',count,inherited),
                               'output':_witness(after,operation,'output',count,allowed_output),
                               'lineage_permission_basis':'declared count-row-identity witnesses only'}
                computed_domains.append({'condition_id':key,'status':'resolved',
                    'input_rows':sorted(input_row_ids(before)),'output_rows':sorted(input_row_ids(after))})
                snapshots[key]=after;lineage_permissions[key]=allowed_output;order.append(key);pending.remove(key)
        parsed['domains']=computed_domains
    parsed.update(binding=deepcopy(binding),parser=PARSER,scope_wire=deepcopy(value),
                  scope_inputs=inputs,scope_compilation={'version':COMPILER,'order':order,'conditions':compiled,
                    'assertion_truth_evaluated':False,'semantic_correctness':'not_proven'})
    return parsed


def parse(sample,text,binding):
    if binding!=request(sample)['binding']:raise ContractError('Program-scope source/method/compiler changed')
    return _compile(sample,expanded.strict_object(text),binding)


def _validated(sample,declaration):
    if declaration['binding']!=request(sample)['binding'] or declaration.get('parser')!=PARSER:
        raise ContractError('Program-scope source/method/compiler changed')
    expected=_compile(sample,declaration['scope_wire'],declaration['binding'])
    if expected!=declaration:raise ContractError('Derived scope or declaration contents changed')
    return expected


def to_contract(sample,declaration):
    value=_validated(sample,declaration)
    value['binding']=expanded.request(sample)['binding']
    return expanded.to_contract(sample,value)


def prepare(sample,state,operations,declaration):
    """原角色事务成功后独立重放范围见证；任何失败都不提交调用者状态。"""
    contract=to_contract(sample,declaration);source=frozenset(f'r{i}' for i in range(len(sample['table']['rows'])))
    final,working,trace=run_role_preparation(state,operations,contract,domains=declaration['domains'],source_row_ids=source)
    current=state;shadow_contract=contract
    for index,operation in enumerate(operations[:-1]):
        candidate,following,steps=run_role_block(current,[operation],shadow_contract,
            domains=declaration['domains'],source_row_ids=source)
        for key in steps[0]['role_contract']['satisfied_here']:
            witness=declaration['scope_compilation']['conditions'][key]
            try:
                _check_scope(current,witness['input'],key,'input')
                _check_scope(candidate,witness['output'],key,'output')
            except ContractError as exc:
                exc.operation_index=index
                raise
        trace[index]['program_scope_verified']=steps[0]['role_contract']['satisfied_here']
        current=candidate;shadow_contract=following
    shadow,_=run_plan(current,[operations[-1]],dependency=False,evidence=True)
    if shadow.signature()!=final.signature() or shadow_contract.tracker!=working.tracker:
        raise ContractError('Independent scope replay changed actual execution')
    return final,working,trace


def verify(sample,prepared,label,contract,declaration):
    _validated(sample,declaration)
    pending=[c for c in contract.tracker.conditions if c.key not in contract.tracker.fulfilled]
    if len(pending)!=1:raise ContractError('Exactly one final scope must remain')
    key=pending[0].key
    _check_scope(prepared,declaration['scope_compilation']['conditions'][key]['input'],key,'assertion input')
    result,done=verify_role_qa(prepared,label,contract,domains=declaration['domains'],
        source_row_ids=frozenset(f'r{i}' for i in range(len(sample['table']['rows']))))
    result['program_scope_verified']=key
    return result,done
