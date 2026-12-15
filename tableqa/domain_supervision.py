"""第三章的独立行域监督协议与审核数据入口。

执行见证说明一条链实际做了什么，不自动证明它理解了题意。正式数据必须
绑定独立条件声明、两份真人审核和原始 train 来源；候选负链也须明确审核。
此模块不注册旧操作解析器，不修改默认方法，不把摘要哈希作为预测目标。
"""
from copy import deepcopy
import json

from .accuracy_repair import transform_plan, qa_messages, ARMS
from .core import TableState, run_plan
from .data import digest, table_fingerprint
from .inference import context, public, system_prompt
from .operation_language import FOUR_TYPES, encode_operations, decode_operations
from .row_abstracts import source_rows
from .row_domain_codec import encode as encode_rows, decode as decode_rows
from .scope_evidence import RULES

METHOD = 'chapter3-domain-contrastive-sft-v1'
PROTOCOL = 'four-types-step-domains-v1'
GROUPS = ('B0','B1','B2','B3','B4')
CHECKS = ('conditions_complete','positive_semantically_valid','domains_valid',
          'evidence_complete','answer_faithful')
DOMAIN_RULES = '''Return exactly operations and step_domains. Each step_domains entry has
step (zero-based), input_rows, output_rows, witness. Rows are ORIGINAL source rN IDs,
sorted by numeric ID, encoded as a list or {"ranges":[[start,end],...]}; [] means empty.
witness contains input_units/output_units: {"source_rows":rows} means one physical
unit per ordered original row; {"groups":[rows,...]} retains one unit per group.
Rows use the same lossless list/ranges encoding; groups may overlap or be empty.
Also return input_columns/output_columns and source_cells:{original_column:rows}.
Keep repeated source groups and physical order; a union alone cannot prove counts.
Declare the effects of the actual operations; do not put an answer in this response.
'''


def require(ok, message):
    """运行期约束不依赖可被 python -O 关闭的 assert。"""
    if not ok:
        raise ValueError(message)


def canonical(value):
    return json.dumps(value,ensure_ascii=False,separators=(',',':'),allow_nan=False)


def _units(state):
    """物理单位逐个保留；不能用原行并集替代聚合后的组数或排序顺序。"""
    result=[]
    for rid in state.row_ids:
        cells={cell for column in state.columns for cell in state.lineage[rid][column]}
        rows={cell.split(':')[0] for cell in cells}
        # count 等派生值的 lineage 通常已含来源；原始零列状态仍保留物理原行。
        if rid.startswith('r') and rid[1:].isdigit(): rows.add(rid)
        result.append(sorted(rows,key=lambda x:int(x[1:])))
    return result


def pack_units(state, row_count):
    """原始连续行按范围打包，聚合组逐组保留；组数与顺序不能压成并集。"""
    units=_units(state)
    if all(rid.startswith('r') and rid[1:].isdigit() for rid in state.row_ids):
        return {'source_rows':encode_rows([u[0] for u in units],row_count)}
    return {'groups':[encode_rows(u,row_count) for u in units]}


def pack_cells(cells, row_count):
    """按原列打包源单元格，减少冗长坐标重复；保留精确集合。"""
    columns={}
    for cell in sorted(cells):
        row,column=cell.split(':')
        columns.setdefault(column,set()).add(row)
    return {c:encode_rows(sorted(rows,key=lambda r:int(r[1:])),row_count) for c,rows in sorted(columns.items())}


def replay_domains(sample, operations):
    """返回每个实际操作的输入/输出域及来源见证，绝不改变原链。"""
    require(1<=len(operations)<=8,'Preparation needs 1..8 operations')
    require(operations[-1].get('op')=='abstract','Preparation must end with abstract')
    require(all(o.get('op') not in {'abstract','answer'} for o in operations[:-1]),'Early terminal operation')
    public_ops=encode_operations(operations,FOUR_TYPES)
    require(decode_operations(public_ops,FOUR_TYPES)==operations,'Noncanonical four-type operations')
    state=TableState.from_table(sample['table']); n=len(state.rows); domains=[]
    for step,op in enumerate(operations):
        before=state
        state,_=run_plan(state,[op],dependency=False)
        inputs,outputs=_units(before),_units(state)
        union=lambda units:sorted({r for unit in units for r in unit},key=lambda r:int(r[1:]))
        domains.append({'step':step,'input_rows':encode_rows(union(inputs),n),
                        'output_rows':encode_rows(union(outputs),n),
                        'witness':{'input_units':pack_units(before,n),'output_units':pack_units(state,n),
                                   'input_columns':list(before.columns),'output_columns':list(state.columns),
                                   'source_cells':pack_cells(state.evidence | {
                                       c for rid in state.row_ids for cells in state.lineage[rid].values() for c in cells},n)}})
    require(state.abstracts_ready and not state.answered,'Invalid final preparation state')
    return domains,state


def envelope(sample, operations):
    domains,_=replay_domains(sample,operations)
    return {'operations':encode_operations(operations,FOUR_TYPES),'step_domains':domains}


def verify_envelope(sample, value):
    """严格验收训练目标；推理端可将此错误只记告警，但不能当作监督批准。"""
    require(isinstance(value,dict) and set(value)=={'operations','step_domains'},'Exact joint envelope required')
    operations=decode_operations(value['operations'],FOUR_TYPES)
    expected=envelope(sample,operations)
    normalized=deepcopy(value);n=len(sample['table']['rows'])
    require(isinstance(normalized['step_domains'],list),'Explicit domain list required')
    def rows(value,ordered=False):
        result=decode_rows(value,n)
        require(result is not None,'Unknown is distinct from an empty verified domain')
        return encode_rows(result if ordered else sorted(result,key=lambda r:int(r[1:])),n)
    for domain in normalized['step_domains']:
        require(isinstance(domain,dict) and set(domain)=={'step','input_rows','output_rows','witness'} and type(domain['step']) is int,
                'Exact per-step domain fields required')
        for side in ['input_rows','output_rows']:domain[side]=rows(domain[side])
        witness=domain['witness']
        require(isinstance(witness,dict) and set(witness)=={'input_units','output_units','input_columns','output_columns','source_cells'},
                'Exact witness fields required')
        for side in ['input_units','output_units']:
            units=witness[side]
            require(isinstance(units,dict) and set(units) in ({'source_rows'},{'groups'}),'Explicit physical-unit shape required')
            if 'source_rows' in units:units['source_rows']=rows(units['source_rows'],ordered=True)
            else:
                require(isinstance(units['groups'],list),'Ordered groups list required')
                units['groups']=[rows(g) for g in units['groups']]
        require(isinstance(witness['source_cells'],dict),'Explicit original-column source-cell map required')
        witness['source_cells']={c:rows(r) for c,r in witness['source_cells'].items()}
    require(normalized==expected,'Declared domains/witness differ from actual execution')
    return operations


def transform(sample, messages, group, *, wire_format='full-v1'):
    from .domain_codec import FORMATS,VERSION,RULES as REF_RULES
    require(group in GROUPS,'Unknown supervision group')
    require(wire_format in FORMATS,'Unknown domain wire format')
    result=transform_plan(sample,messages,'R2')
    result[0]['content']+='\n'+RULES
    if group in {'B2','B3','B4'}: result[0]['content']+='\n'+(REF_RULES if wire_format==VERSION else DOMAIN_RULES)
    return result


def plan_messages(sample, cfg, group, *, wire_format='full-v1'):
    """与实际 predict_row_qa 的首次上下文逐字一致，不含参考和私有审核字段。"""
    require(cfg.mode=='A4' and cfg.operation_protocol==FOUR_TYPES,'Explicit A4/four-types-v2 required')
    require(cfg.max_repairs==1,'One shared repair required')
    state=TableState.from_table(sample['table'])
    messages=[{'role':'system','content':system_prompt(cfg.mode,cfg.typed_quantities,
               cfg.semantic_extract,cfg.tool_demonstrations,FOUR_TYPES)},
              {'role':'user','content':context(public(sample),state,[],cfg.mode,cfg.compact,
               cfg.evidence,cfg.max_block,readable_evidence=cfg.readable_evidence,operation_protocol=FOUR_TYPES)}]
    return transform(public(sample),messages,group,wire_format=wire_format)


def mutations(operations):
    """最多两个待审候选；变化本身不构成语义错误证明。"""
    candidates=[]
    for index,op in enumerate(operations[:-1]):
        if op['op'] in {'filter','select','sort','group_aggregate'}:
            candidate=deepcopy(operations);candidate.pop(index)
            candidates.append({'kind':'delete_step','step':index,'operations':candidate})
        if op.get('op')=='filter' and op.get('cmp')=='in' and isinstance(op.get('value'),list) and len(op['value'])>1:
            candidate=deepcopy(operations);candidate[index].update(cmp='eq',value=op['value'][0])
            candidates.append({'kind':'drop_alternatives','step':index,'operations':candidate})
        elif op.get('op')=='sort':
            candidate=deepcopy(operations);candidate[index]['descending']=not op.get('descending',False)
            candidates.append({'kind':'reverse_sort','step':index,'operations':candidate})
    unique={digest(c['operations']):c for c in candidates if c['operations']!=operations}
    return [dict(unique[k],candidate_hash=k) for k in sorted(unique)[:2]]


def make_packet(sample, operations, conditions):
    """仅收 train；声明由外部独立提供，不能从实际计划反推后称为题意真值。"""
    require(sample['split']=='train' and sample['dataset'] in {'wikitq','tabfact'},'WikiTQ/TabFact train only')
    require(sample['task']=={'wikitq':'short','tabfact':'verification'}[sample['dataset']],'Dataset/task differs')
    from .row_abstracts import validate_answer
    validate_answer({'answer':sample['reference']},sample['task'])
    require(isinstance(conditions,list) and bool(conditions),'Independent conditions required')
    seen=set()
    for condition in conditions:
        require(isinstance(condition,dict) and isinstance(condition.get('id'),str) and condition['id'] not in seen,'Unique condition IDs required')
        require(isinstance(condition.get('quote'),str) and bool(condition['quote'].strip()) and
                condition['quote'].casefold() in sample['question'].casefold(),'Condition quote must bind question')
        seen.add(condition['id'])
    payload={'method':METHOD,'sample':deepcopy(sample),'conditions':deepcopy(conditions),
             'positive':envelope(sample,operations),'negative_candidates':mutations(operations)}
    return {'payload':payload,'packet_hash':digest(payload)}


def review_template(packet):
    """只生成空白字段，不生成 human 类型、批准结论或语义标签。"""
    return {'packet_hash':packet['packet_hash'],'reviewer_id':None,'reviewer_type':None,
            'checks':dict.fromkeys(CHECKS),'negative_invalid':{
                c['candidate_hash']:None for c in packet['payload']['negative_candidates']},'notes':''}


class IsolationIndex:
    """隔离注册表只索引身份，不把开发题面或答案传入训练消息。"""
    def __init__(self, samples):
        self.datasets={}
        for s in samples:
            cells=s.get('cell_bag');fp=s.get('structure')
            if 'table' in s:
                fp=table_fingerprint(s['table'])
                cells=digest(sorted(canonical(v) for row in s['table']['rows'] for v in row))
            require(fp is not None and s.get('table_id') is not None,'Unresolved isolation identity; complete registry first')
            sets=self.datasets.setdefault(s['dataset'],[set(),set(),set(),set()])
            for target,value in zip(sets,[s['id'],s['table_id'],fp,cells]):
                if value is not None:target.add(value)

    def check(self,sample):
        sets=self.datasets.get(sample['dataset'])
        if sets is None:return
        values=[sample['id'],sample['table_id'],table_fingerprint(sample['table']),
                digest(sorted(canonical(v) for row in sample['table']['rows'] for v in row))]
        require(not any(v in s for v,s in zip(values,sets)),'Held-out source/table overlap')

    def __bool__(self):return bool(self.datasets)


def approve(packet, reviews, blocked_samples=()):
    """双人一致批准后才建训练记录；未知和分歧不以默认值补齐。"""
    payload=packet['payload'];sample=payload['sample']
    require(packet['packet_hash']==digest(payload) and payload['method']==METHOD,'Review packet changed')
    require(sample['split']=='train' and sample['dataset'] in {'wikitq','tabfact'},'Nontrain or unsupported source')
    # 重新构造来源、条件、正链及候选，防止修改 payload 后只重算外层摘要绕过验收。
    operations=verify_envelope(sample,payload['positive'])
    require(make_packet(sample,operations,payload['conditions'])==packet,'Noncanonical review packet')
    index=blocked_samples if isinstance(blocked_samples,IsolationIndex) else IsolationIndex(blocked_samples)
    index.check(sample)
    require(len(reviews)==2,'Two independent human reviews required')
    identities=[];negative_sets=[]
    expected={c['candidate_hash'] for c in payload['negative_candidates']}
    for review in reviews:
        require(review.get('packet_hash')==packet['packet_hash'],'Review binding differs')
        require(review.get('reviewer_type')=='human' and isinstance(review.get('reviewer_id'),str) and
                bool(review['reviewer_id'].strip()),'Identified human review required')
        require(set(review.get('checks',{}))==set(CHECKS) and all(review['checks'][c] is True for c in CHECKS),'Positive semantic approval missing')
        require(set(review.get('negative_invalid',{}))==expected,'Negative review coverage differs')
        require(all(value is None or type(value) is bool for value in review['negative_invalid'].values()),'Invalid negative label')
        identities.append(review['reviewer_id'].strip());negative_sets.append({k for k,v in review['negative_invalid'].items() if v is True})
    require(len(set(identities))==2,'Reviews must be independent identities')
    approved=sorted(negative_sets[0]&negative_sets[1])
    require(bool(approved),'No unanimously verified negative pair; retain in coverage report')
    chosen=next(c for c in payload['negative_candidates'] if c['candidate_hash']==approved[0])
    # 只用两种方法都可表示的操作串，负链不能靠非法字段或封装暴露标签。
    negative=encode_operations(chosen['operations'],FOUR_TYPES)
    return {'method':METHOD,'sample':deepcopy(sample),'packet_hash':packet['packet_hash'],
            'review_hash':digest(reviews),'positive':deepcopy(payload['positive']),
            'negative_operations':negative,'negative_hash':approved[0],
            'conditions':deepcopy(payload['conditions']),'human_approved':True}


def build_record(packet, reviews, cfg, group, blocked_samples=(), *, wire_format='full-v1'):
    """所有组共享同一获批正负来源，B0/B2也不暗中使用更大的来源池。"""
    approved=approve(packet,reviews,blocked_samples)
    return _build_approved_record(approved, {'packet': packet, 'reviews': reviews}, cfg, group, wire_format)


def _build_approved_record(approved, approval, cfg, group, wire_format):
    """原始审核与补充审核共享同一训练提示、证据和目标构造。"""
    sample=approved['sample'];ops=decode_operations(approved['positive']['operations'],FOUR_TYPES)
    _,state=replay_domains(sample,ops)
    rows=source_rows(public(sample),state,ops)
    result={**approved,'group':group,'messages':plan_messages(sample,cfg,group,wire_format=wire_format),
            'qa_messages':qa_messages(sample,rows,ARMS[sample['dataset']]),
            'qa_target':canonical({'answer':sample['reference']}),
            'operation_protocol':PROTOCOL if group in {'B2','B3','B4'} else FOUR_TYPES,
            'schema':METHOD,'settings_hash':digest(vars(cfg)),
            'approval':deepcopy(approval)}
    if wire_format!='full-v1':
        result.update(domain_wire_format=wire_format)
        if group in {'B2','B3','B4'}:result['operation_protocol']='four-types-step-domain-refs-v1'
    return result


def validate_record(record, cfg, blocked_samples):
    """训练前重建全部审核与目标，不能仅相信 human_approved 布尔字段。"""
    evidence=record['approval']
    wire_format=record.get('domain_wire_format','full-v1')
    if 'supplemental' in evidence:
        from .domain_supplemental import build_supplemental_record
        rebuilt=build_supplemental_record(evidence['supplemental'],cfg,record['group'],blocked_samples,
                                          wire_format=wire_format)
    else:
        rebuilt=build_record(evidence['packet'],evidence['reviews'],cfg,record['group'],blocked_samples,
                             wire_format=wire_format)
    require(rebuilt==record,'Training record differs from approved reconstruction')
    return rebuilt
