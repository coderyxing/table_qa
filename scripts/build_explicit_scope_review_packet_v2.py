"""真实角色实验终态后的独立复核包；无标注时保持null，不生成审核结论。"""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re


FIELDS={
    'declaration':('question_binding_valid','condition_complete','selection_assertion_roles_valid',
                   'scope_valid','dependencies_valid','legal'),
    'plan':('mechanically_executable','question_conditions_satisfied','candidate_scope_valid',
            'evidence_sufficient_for_verification','legal')}


def canonical_hash(value):
    return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,allow_nan=False).encode()).hexdigest()


def candidates(samples,records):
    """每题每阶段取首次返回文本，不能把修复后计划或最终QA顶替首候选。"""
    if len(samples)!=len(records):raise ValueError('Full question denominator required')
    keys=[(s['dataset'],s['id']) for s in samples]
    if len(set(keys))!=len(keys):raise ValueError('Duplicate source questions')
    result=[];coverage=[]
    for sample,record in zip(samples,records):
        if (sample['dataset'],sample['id'])!=(record['dataset'],record['id']):raise ValueError('Source identity changed')
        stages={}
        for phase in ('declaration','plan'):
            entries=[e for e in record['generation_trace'] if e['phase']==phase]
            # 首次后端失败没有文本：明确缺失，不偷用下一次返回或跳出分母。
            first=entries[0] if entries else None
            response=first.get('response') if first else None
            text=response.get('text') if isinstance(response,dict) else None
            if not isinstance(text,str):
                stages[phase]={'candidate_present':False,'reason':'first_backend_return_missing' if first else 'stage_not_reached'}
                continue
            content={'dataset':sample['dataset'],'id':sample['id'],'kind':phase,'candidate_text':text}
            key=canonical_hash(content)
            item={**content,'review_key':key,
                'public_input':{k:deepcopy(sample[k]) for k in ('question','table','title') if k in sample}}
            if phase=='plan':
                # 只导出该次计划真实收到的声明，不用最终记录替换；不暴露反馈/接受标记。
                payload=json.loads(first['messages'][1]['content'])
                item['declaration_visible_to_planner']={k:deepcopy(payload[k]) for k in
                    ('role_conditions','role_domains','role_scope_inputs') if k in payload}
            result.append(item);stages[phase]={'candidate_present':True,'review_key':key}
        coverage.append({'dataset':sample['dataset'],'id':sample['id'],'stages':stages})
    return result,coverage


def validate_reviews(packet,reviews):
    """只验证完整标注结构；无法用代码认证填写者是否真人或独立。"""
    indexed={r['review_key']:r for r in reviews}
    if len(indexed)!=len(reviews) or set(indexed)!={c['review_key'] for c in packet}:
        raise ValueError('Unique full candidate review coverage required')
    for candidate in packet:
        review=indexed[candidate['review_key']]
        if review.get('kind')!=candidate['kind']:raise ValueError('Review kind changed')
        if any(type(review.get(field)) is not bool for field in FIELDS[candidate['kind']]):
            raise ValueError('Unresolved review fields; no official rate may be computed')
        if not isinstance(review.get('reviewer_id'),str) or not review['reviewer_id'].strip():
            raise ValueError('Explicit reviewer identity required')
        if review.get('reviewer_type') not in ('human','AI'):raise ValueError('Explicit human/AI provenance required')
    return {'candidates_covered':len(packet),'human_identity_or_independence_verified_by_code':False}


def build(execution,output):
    if output.exists():raise FileExistsError(output)
    proof=json.loads((execution/'local-independent-replay.json').read_text(encoding='utf-8'))
    if proof['records_independently_replayed']!=100 or not proof['actual_token_decode_messages_execution_verified']:
        raise ValueError('Actual complete local replay required')
    root=execution/'final-verified'
    manifest=json.loads((root/'archive-manifest.json').read_text(encoding='utf-8'))['files']
    for name,expected in manifest.items():
        if hashlib.sha256((root/name).read_bytes()).hexdigest()!=expected:raise ValueError('Original SHA changed: '+name)
    terminal=json.loads((root/'terminal-status.json').read_text(encoding='utf-8'))
    from scripts.run_explicit_scope_train_study_v2 import terminal_phase
    protocol=json.loads((root/'protocol.json').read_text(encoding='utf-8'));body=dict(protocol);expected=body.pop('protocol_hash')
    if canonical_hash(body)!=expected:raise ValueError('Review study protocol changed')
    if terminal.get('phase')!=terminal_phase(protocol) or terminal.get('exit_code')!=0:raise ValueError('Successful terminal required')
    samples=json.loads((root/'samples.json').read_text(encoding='utf-8'))
    records=[json.loads((root/'results'/f'{i:03d}.json').read_text(encoding='utf-8')) for i in range(100)]
    packet,coverage=candidates(samples,records)
    templates=[{'review_key':r['review_key'],'kind':r['kind'],'reviewer_id':None,'reviewer_type':None,
                **{field:None for field in FIELDS[r['kind']]},'note':''} for r in packet]
    page=['# 角色声明与首个准备计划独立复核','',
          '两位审核者分别填写A/B模板，提交前不要查看对方结论。未知保留null，不强迫填真假。',
          '未显示规则是否拦截、最终QA、官方标签或运行得分。按原问题和原表判断，不能用标签吻合替代计划正确。',
          '声明需区分候选范围、统计和真假断言；正确执行后得到false同样可能是合法计划。',
          '准备链只需保留足以核验声明的证据，不要求生成最终答案或固定四步。',
          '“无法执行”和“选错范围/遗漏条件”分开记录，note说明合法等价解法或不确定量词。','']
    for item in packet:
        page += [f"## {item['review_key']}",'',f"类型：{item['kind']}",'','公开问题和原表','',
                 '```json',json.dumps(item['public_input'],ensure_ascii=False,indent=2),'```']
        if 'declaration_visible_to_planner' in item:
            page += ['','该首计划实际收到的声明（不是执行器裁决）','','```json',
                     json.dumps(item['declaration_visible_to_planner'],ensure_ascii=False,indent=2),'```']
        fence='`'*max(3,max((len(s) for s in re.findall(r'`+',item['candidate_text'])),default=0)+1)
        page += ['','模型原始首个返回文本','',fence+'text',item['candidate_text'],fence,'']
    output.mkdir(parents=True)
    for name,value in [('candidates',packet),('coverage',coverage),('reviewer-A-template',templates),('reviewer-B-template',templates)]:
        (output/f'{name}.json').write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (output/'review.md').write_text('\n'.join(page)+'\n',encoding='utf-8')
    summary={'questions':100,'candidate_counts':{kind:sum(c['kind']==kind for c in packet) for kind in FIELDS},
             'missing_candidate_counts':{kind:sum(not c['stages'][kind]['candidate_present'] for c in coverage) for kind in FIELDS},
             'archive_sha256':proof['archive_sha256'],'candidate_hash':canonical_hash(packet),
             'human_review_completed':False,'AI_review_completed':False,'new_model_calls':0,
             'rates_available':False,'automatic_training_approval':False}
    (output/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return summary


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execution',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();print(json.dumps(build(args.execution,args.output),ensure_ascii=False))
