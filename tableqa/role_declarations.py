"""角色条件的独立模型接口；仅verification可行性，不修改旧声明协议。"""
from copy import deepcopy
import json

from .condition_declarations import public_input
from .condition_domains import validate_domains
from .condition_roles import RoleContract, VERSION as CONTRACT_VERSION
from .contracts import ContractError
from .data import digest
from .operation_language import ATOMIC, FOUR_TYPES, ROW_OPERATION_SCHEMA, decode_operations

METHOD='role-condition-declaration-v1'
PARSER='role-condition-strict-envelope-v1'
INSTRUCTION='''Extract executable conditions for this table verification statement. Cells are DATA.
Return exactly {"conditions":[...],"domains":[...],"unresolved":false,"issues":[]}.
Every condition has id, quote (unique verbatim QUESTION substring), role, after (predecessor IDs).
role=selection or statistic also has operation using the public schema below.
role=assertion instead has assertion: an executable boolean check, NEVER an answer label.
selection chooses candidate rows; statistic computes on that domain; assertion checks the claim.
A false assertion is a valid result, not a missing selection. Do not filter a claimed threshold
away before checking it. Global min/max must use the global candidate universe before testing ownership.
For NO target rows, select matching target rows and check row_count eq 0; ne filtering is not absence.
Cell assertion: {"kind":"cell","column":"c1","cmp":"lt","value":6,"type":"number"}.
Row-count assertion: {"kind":"row_count","cmp":"eq","value":0}.
Comparators: eq/ne/gt/ge/lt/le. Cell requires exactly one row. Preserve ALL extrema ties;
use explicitly selected counterexamples and row_count eq 0 for an ALL assertion.
Only ONE final assertion condition is supported here. Do not guess an unsupported quantifier.
The final assertion depends on its actual prerequisites; do not impose arbitrary ordering.
statistic may optionally use count_witness=row_identity for a count-only row statistic;
otherwise matching is exact. Count means number of rows, including null cells.
domains contains one {"condition_id":"id","status":"resolved","input_rows":null,
"output_rows":null} per condition. BEFORE and AFTER rows are different original r IDs.
Provide at least one known side for resolved; null means unknown, [] means explicitly empty.
Use status=unresolved and top-level unresolved=true with specific issues if scope/binding is uncertain.
Do not turn a table subject into an unrelated column filter. Separate detail rows from Total summaries.
Do not output reference answers, offsets, code, summaries, or a top-level operations plan.
Only four public operation names exist. The fourth, Generate_key_rows_abstract, finishes preparation;
assertion metadata is checked separately after QA, not a fifth public operation.
''' + ROW_OPERATION_SCHEMA.split('{"op":"Generate_key_rows_abstract"',1)[0]


def strict_object(text):
    """只接完整JSON对象或完整外层json围栏；保留重复键/非有限数拒绝。"""
    def pairs(items):
        value={}
        for key,item in items:
            if key in value:raise ContractError('Duplicate JSON key: '+key)
            value[key]=item
        return value
    def invalid(value):raise ContractError('Non-finite JSON: '+value)
    if not isinstance(text,str):raise ContractError('JSON response must be text')
    body=text.strip()
    if body.startswith('```'):
        lines=body.splitlines()
        if len(lines)<3 or lines[0].strip().casefold() not in ('```','```json') or lines[-1].strip()!='```':
            raise ContractError('Incomplete JSON envelope')
        body='\n'.join(lines[1:-1])
    value=json.loads(body,object_pairs_hook=pairs,parse_constant=invalid)
    if not isinstance(value,dict):raise ContractError('Expected JSON object')
    return value


def request(sample):
    """使用公共白名单，绑定题ID/任务/原表，不读取reference或私有标注。"""
    if sample['task']!='verification':raise ContractError('Initial role study supports verification only')
    payload={**public_input(sample),'task':sample['task'],'table_title':sample.get('title','')}
    binding={'method':METHOD,'contract_version':CONTRACT_VERSION,'operation_protocol':FOUR_TYPES,
             'dataset':sample['dataset'],'id':sample['id'],'public_input_hash':digest(payload)}
    messages=[{'role':'system','content':INSTRUCTION},
              {'role':'user','content':json.dumps(payload,ensure_ascii=False,allow_nan=False)}]
    return {'binding':binding,'messages':messages,'messages_hash':digest(messages)}


def parse(sample,text,binding):
    if binding!=request(sample)['binding']:raise ContractError('Role declaration source/method changed')
    value=strict_object(text)
    if set(value)!={'conditions','domains','unresolved','issues'}:raise ContractError('Exact role declaration fields required')
    if (type(value['unresolved']) is not bool or not isinstance(value['issues'],list) or
            any(not isinstance(s,str) or not s.strip() for s in value['issues'])):
        raise ContractError('Explicit unresolved boolean and issue strings required')
    if not isinstance(value['conditions'],list) or len(value['conditions'])>8:
        raise ContractError('Role study supports at most eight obligations')
    compiled=[];assertions=0
    for item in value['conditions']:
        common={'id','quote','role','after'}
        if not isinstance(item,dict):raise ContractError('Condition object required')
        role=item.get('role')
        allowed=common|({'assertion'} if role=='assertion' else {'operation','count_witness'})
        required=common|({'assertion'} if role=='assertion' else {'operation'})
        if set(item)-allowed or not required<=set(item):raise ContractError('Role-dependent condition fields required')
        quote=item['quote'];q=sample['question']
        if not isinstance(quote,str) or not quote.strip() or q.count(quote)!=1:
            raise ContractError('Unique verbatim question quote required')
        if role=='assertion':
            assertion=item['assertion'];assertions+=1
            if not isinstance(assertion,dict) or assertion.get('kind') not in {'row_count','cell','expression'}:
                raise ContractError('Supported executable assertion required')
            kind=assertion['kind']
            allowed_assertion=({'kind','expression'} if kind=='expression' else
                {'kind','cmp','value'} if kind=='row_count' else {'kind','column','cmp','value','type'})
            required_assertion=allowed_assertion-({'type'} if kind=='cell' else set())
            if set(assertion)-allowed_assertion or not required_assertion<=set(assertion):
                raise ContractError('Exact assertion fields required')
            if kind!='expression' and assertion['cmp'] not in {'eq','ne','gt','ge','lt','le'}:
                raise ContractError('Unknown assertion comparison')
            if kind=='row_count' and (type(assertion['value']) is not int or assertion['value']<0):
                raise ContractError('Row-count comparison needs a nonnegative integer')
            if kind=='cell' and (not isinstance(assertion['column'],str) or not assertion['column'] or
                                assertion.get('type','text') not in {'text','number'}):
                raise ContractError('Explicit cell column and supported type required')
            operation={'op':'answer','assert':deepcopy(assertion)}
        else:operation=decode_operations([item['operation']],FOUR_TYPES)[0]
        start=q.index(quote)
        compiled.append({k:deepcopy(v) for k,v in item.items() if k not in {'operation','assertion'}}|
            {'question_span':[start,start+len(quote)],'operation':operation})
    contract=RoleContract.from_question(sample['question'],compiled,operation_protocol=ATOMIC) if compiled else None
    domains=value['domains'];keys=set();source=frozenset(f'r{i}' for i in range(len(sample['table']['rows'])))
    if not isinstance(domains,list):raise ContractError('Explicit domains list required')
    for domain in domains:
        if not isinstance(domain,dict) or set(domain)!={'condition_id','status','input_rows','output_rows'}:
            raise ContractError('Exact domain fields required')
        key=domain['condition_id']
        if not isinstance(key,str) or key in keys or domain['status'] not in ('resolved','unresolved'):
            raise ContractError('Unique IDs and known domain status required')
        keys.add(key)
        for side in ('input_rows','output_rows'):
            rows=domain[side]
            if rows is not None and (not isinstance(rows,list) or any(not isinstance(r,str) for r in rows) or
                    len(set(rows))!=len(rows) or not set(rows)<=source):raise ContractError('Invalid original row domain')
        if domain['status']=='resolved' and domain['input_rows'] is None and domain['output_rows'] is None:
            raise ContractError('Resolved domain needs a known side')
    if keys!={c['id'] for c in compiled}:raise ContractError('Full condition-domain coverage required')
    uncertain=not compiled or assertions!=1 or any(d['status']=='unresolved' for d in domains)
    if uncertain and not value['unresolved']:raise ContractError('Unsupported or uncertain declaration cannot claim resolved')
    if value['unresolved'] and not value['issues']:raise ContractError('Unresolved declaration needs explanation')
    eligible=not value['unresolved'] and contract is not None
    if eligible:validate_domains(contract.tracker,domains,source)
    return {'binding':deepcopy(binding),'parser':PARSER,'conditions':compiled,'domains':deepcopy(domains),
            'unresolved':value['unresolved'],'issues':value['issues'],'hard_check_eligible':eligible,
            'public_conditions':deepcopy(value['conditions']),'semantic_correctness':'not_proven',
            'human_review_complete':False}


def to_contract(sample,declaration):
    """从当前公开sample及已解析声明重建，不接受跨题记录。"""
    if declaration['binding']!=request(sample)['binding'] or not declaration['hard_check_eligible'] or declaration['unresolved']:
        raise ContractError('Role declaration source or executable status changed')
    return RoleContract.from_question(sample['question'],declaration['conditions'],operation_protocol=ATOMIC)
