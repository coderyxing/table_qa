"""独立CPU条件契约：区分候选选择、统计与断言，不重写实际操作。

角色和前置关系必须显式声明；false断言可以是正确完成，不等于违反条件。
统计行数见证只证明本来源/当前输入上的计数义务，不声称来源证据完整等价。
未接默认推理或第四章，不自动迁移旧声明，不增加四类公开操作。
"""
from copy import deepcopy
from dataclasses import dataclass, replace
import json

from .condition_domains import validate_domains
from .contracts import ContractError, ObligationTracker, fingerprint, input_row_ids
from .core import ExecutionError, run_plan, validate_plan
from .data import digest
from .operation_language import ATOMIC, decode_operations

VERSION='condition-selection-statistic-assertion-cpu-v1'


@dataclass(frozen=True)
class RoleContract:
    tracker: ObligationTracker
    roles: tuple
    count_row_identity_ids: frozenset
    prepared_state_hash: str | None = None
    prepared_domains_hash: str | None = None
    prepared_contract_hash: str | None = None

    def __post_init__(self):
        if not isinstance(self.tracker,ObligationTracker) or not isinstance(self.roles,tuple):
            raise ContractError('Immutable tracker and explicit role tuple required')
        mapping=dict(self.roles)
        if len(mapping)!=len(self.roles) or set(mapping)!={c.key for c in self.tracker.conditions} or any(
                r not in {'selection','statistic','assertion'} for r in mapping.values()):
            raise ContractError('Role mapping must cover all unique condition IDs')
        if not isinstance(self.count_row_identity_ids,frozenset) or not self.count_row_identity_ids<={
                k for k,r in self.roles if r=='statistic'}:
            raise ContractError('Count witnesses must belong to statistic conditions')
        bindings=(self.prepared_state_hash,self.prepared_domains_hash,self.prepared_contract_hash)
        if any(v is None for v in bindings) and not all(v is None for v in bindings):
            raise ContractError('Prepared state, domain and contract bindings must be recorded together')

    @classmethod
    def from_question(cls,question,conditions,*,operation_protocol):
        """复用题面跨度/依赖校验；额外角色字段不能偷带参考或合法标签。"""
        if not isinstance(conditions,list):raise ContractError('Explicit role conditions required')
        plain=[];roles=[];count_ids=set()
        for condition in conditions:
            if not isinstance(condition,dict) or set(condition)-{
                    'id','quote','question_span','operation','after','role','count_witness'}:
                raise ContractError('Unexpected role condition fields')
            role=condition.get('role')
            if not isinstance(condition.get('operation'),dict):raise ContractError('Explicit operation object required')
            operation=decode_operations([condition.get('operation')],operation_protocol)[0]
            if role=='selection':
                if operation.get('op') not in {'filter','select','sort','project'}:
                    raise ContractError('Selection role must bind a selection/order operation')
            elif role=='statistic':
                if operation.get('op')!='group_aggregate':raise ContractError('Statistic role requires aggregation')
            elif role=='assertion':
                if (operation.get('op')!='answer' or set(operation)-{'op','assert','requires_feedback'}
                    or not isinstance(operation.get('assert'),dict)):
                    raise ContractError('Assertion role requires executable assertion, not a selection or literal label')
            else:raise ContractError('Unknown condition role')
            witness=condition.get('count_witness','exact')
            if witness not in {'exact','row_identity'}:raise ContractError('Unknown count witness policy')
            if witness=='row_identity':
                if role!='statistic' or not _count_shape(operation):
                    raise ContractError('Row-identity witness is restricted to count-only statistics')
                count_ids.add(condition['id'])
            plain.append({k:deepcopy(v) for k,v in condition.items() if k not in {'role','count_witness','operation'}}|{'operation':operation})
            roles.append((condition['id'],role))
        return cls(ObligationTracker.from_question(question,plain),tuple(roles),frozenset(count_ids))


def _count_shape(operation):
    """仅忽略count的可选column；分组键、输出名、聚合数量等仍逐字约束。"""
    if operation.get('op')!='group_aggregate':return None
    aggregations=operation.get('aggregations')
    if not isinstance(aggregations,list) or not aggregations or any(
            not isinstance(a,dict) or a.get('fn')!='count' for a in aggregations):return None
    result=deepcopy(operation)
    for agg in result['aggregations']:agg.pop('column',None)
    return fingerprint(result)


def count_row_identity_witness(state,declared,actual):
    """两边独立执行，绑定实际前缀和源行；保留真实结果及证据差异。"""
    shape=_count_shape(declared)
    if shape is None or shape!=_count_shape(actual):return None
    try:
        expected,_=run_plan(state,[declared],dependency=False,evidence=True)
        executed,_=run_plan(state,[actual],dependency=False,evidence=True)
    except ExecutionError:return None
    if (expected.columns!=executed.columns or expected.rows!=executed.rows or
            input_row_ids(expected)!=input_row_ids(executed)):return None
    return {'kind':'count_row_identity','source_state_hash':digest(state.signature()),
            'declared_operation':deepcopy(declared),'actual_operation':deepcopy(actual),
            'source_row_ids':sorted(input_row_ids(state)),
            'count_values_equal':True,'contributing_rows_equal':True,
            'full_signature_equal':expected.signature()==executed.signature(),
            'lineage_equal':expected.lineage==executed.lineage,
            'evidence_equal':expected.evidence==executed.evidence,
            'universal_operation_equivalence_proven':False}


def run_role_block(state,operations,contract,*,domains=None,source_row_ids=None):
    """事务性推进角色义务；值见证不替换实际操作、来源或终点签名。"""
    validate_plan(state,operations)
    tracker=contract.tracker
    declared_domains=validate_domains(tracker,domains,source_row_ids) if domains is not None else None
    current=state;trace=[]
    for index,operation in enumerate(operations):
        try:
            substitutions={};witnesses={}
            for condition in tracker.conditions:
                if condition.key in tracker.fulfilled or condition.key not in contract.count_row_identity_ids:continue
                if condition.operation_json==fingerprint(operation):continue
                witness=count_row_identity_witness(current,json.loads(condition.operation_json),operation)
                if witness:
                    substitutions[condition.key]=fingerprint(operation);witnesses[condition.key]=witness
            # 只为本次匹配提供已验证见证，不改永久声明或实际操作。
            temporary=replace(tracker,conditions=tuple(replace(c,operation_json=substitutions[c.key])
                if c.key in substitutions else c for c in tracker.conditions))
            following,matched=temporary.before_operation(current,operation)
            before=input_row_ids(current)
            if declared_domains is not None:
                for key in sorted(matched):
                    expected=declared_domains[key]['input_rows']
                    if expected is not None and before!=expected:raise ContractError(f'Incorrect explicit input domain: {key}')
            candidate,steps=run_plan(current,[operation],dependency=False,evidence=True)
            after=input_row_ids(candidate)
            if declared_domains is not None:
                for key in sorted(matched):
                    expected=declared_domains[key]['output_rows']
                    if expected is not None and after!=expected:raise ContractError(f'Incorrect explicit output domain: {key}')
        except ExecutionError as exc:
            exc.operation_index=index
            raise
        current=candidate;tracker=replace(tracker,fulfilled=following.fulfilled)
        steps[0]['role_contract']={'version':VERSION,'satisfied_here':sorted(matched),
            'roles':{k:dict(contract.roles)[k] for k in sorted(matched)},
            'count_witnesses':{k:witnesses[k] for k in sorted(matched) if k in witnesses},
            'input_row_ids':sorted(before),'output_row_ids':sorted(after)}
        trace.extend(steps)
    return current,replace(contract,tracker=tracker),trace


def run_role_preparation(state,operations,contract,*,domains=None,source_row_ids=None):
    """独立两阶段CPU入口：四类准备链结束时只延后断言，不能延后筛选或统计。"""
    if (not operations or operations[-1].get('op')!='abstract' or
            any(op.get('op') in {'answer','abstract'} for op in operations[:-1])):
        raise ContractError('Preparation must finish once with abstract and contain no final answer')
    assertion_ids={k for k,r in contract.roles if r=='assertion'}
    if len(assertion_ids)!=1:raise ContractError('Label preparation requires one explicit final assertion')
    validate_plan(state,operations)
    current,working,trace=run_role_block(state,operations[:-1],contract,domains=domains,source_row_ids=source_row_ids)
    pending={c.key for c in working.tracker.conditions if c.key not in working.tracker.fulfilled}
    if pending!=assertion_ids:raise ContractError('Only the final assertion may be deferred to QA')
    assertion=next(c for c in working.tracker.conditions if c.key in assertion_ids)
    if not assertion.after<=working.tracker.fulfilled:raise ContractError('Assertion prerequisites remain unfulfilled')
    final,steps=run_plan(current,[operations[-1]],dependency=False,evidence=True)
    steps[0]['role_contract']={'version':VERSION,'satisfied_here':[],
                              'deferred_assertions':sorted(assertion_ids)}
    binding=digest([domains,sorted(source_row_ids) if source_row_ids is not None else None])
    return final,replace(working,prepared_state_hash=digest(final.signature()),prepared_domains_hash=binding,
                         prepared_contract_hash=contract_hash(working)),trace+steps


def contract_hash(contract):
    """绑定声明本身和已履行义务，禁止QA阶段调换断言或伪造前缀完成。"""
    return digest({'conditions':[(c.key,c.question_start,c.question_end,c.quote,c.operation_json,
                    sorted(c.required_columns),sorted(c.after)) for c in contract.tracker.conditions],
                   'fulfilled':sorted(contract.tracker.fulfilled),'roles':contract.roles,
                   'count_row_identity_ids':sorted(contract.count_row_identity_ids)})


def verify_role_qa(prepared,predicted_label,contract,*,domains=None,source_row_ids=None):
    """在独立快照计算声明断言，仅核对3B标签，不修改标签或重开实际准备状态。"""
    if not prepared.abstracts_ready or prepared.answered:raise ContractError('An actual prepared state is required')
    if (contract.prepared_state_hash!=digest(prepared.signature()) or contract.prepared_domains_hash!=
            digest([domains,sorted(source_row_ids) if source_row_ids is not None else None]) or
            contract.prepared_contract_hash!=contract_hash(contract)):
        raise ContractError('Prepared source/evidence/domain binding changed')
    if type(predicted_label) is not int or predicted_label not in (0,1):raise ContractError('QA must provide integer label 0 or 1')
    pending=[c for c in contract.tracker.conditions if c.key not in contract.tracker.fulfilled]
    if len(pending)!=1 or dict(contract.roles)[pending[0].key]!='assertion':
        raise ContractError('Exactly one final assertion must remain for QA')
    source_signature=prepared.signature()
    # core仍禁止abstract之后执行；只在验证快照取消终止标志，用同一个真实断言求值器。
    scratch=deepcopy(prepared);scratch.abstracts_ready=False
    checked,working,trace=run_role_block(scratch,[json.loads(pending[0].operation_json)],contract,
                                       domains=domains,source_row_ids=source_row_ids)
    if prepared.signature()!=source_signature:raise ContractError('QA verification modified prepared evidence')
    return {'version':VERSION,'accepted':predicted_label==checked.answer,
            'predicted_label':predicted_label,'declared_assertion_value':checked.answer,
            'prepared_state_hash':digest(source_signature),'verification_trace':trace,
            'actual_prepared_state_unchanged':True,'semantic_correctness':'not_proven',
            'human_review_complete':False},working
