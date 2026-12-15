"""独立重放通过后追加成本与预算诊断，不改变答案、分数、方法或采用规则。

仅对已验SHA的两组完整归档运行。成本只合并准备与独占QA子账本，
未知token保持null；中途输出、幸存题比例均不能替代完整100题主指标。
"""
import argparse
import hashlib
import json
from pathlib import Path


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def nonoverlap_cost(records):
    """模型失败前未知的token不能用0冒充；QA父账本已含准备，绝不再相加。"""
    keys=('model_seconds','input_tokens','output_tokens')
    result={k:0 for k in keys};phases={}
    for r in records:
        prep,pred=r['preparation'],r['prediction']
        for metrics in (prep['metrics'],pred['metrics']['qa']):
            for key in keys:
                if metrics.get(key) is None:result[key]=None
                elif result[key] is not None:result[key]+=metrics[key]
        for e in prep['generation_trace']+pred['generation_trace']:
            row=phases.setdefault(e['phase'],{'attempts':0,'responses':0})
            row['attempts']+=1;row['responses']+=e['response'] is not None
    return {'totals':result,'phases':phases,'time_scope':'generation backend only; excludes loading; not online end-to-end'}


def analyze(base):
    def load(path):return json.loads(path.read_text(encoding='utf-8'))
    target=base/'diagnostic-and-costs.json'
    if target.exists():raise ValueError('Preserve previous diagnostic')
    proof=load(base/'local-independent-replay.json');original=base/'final-verified';work=base/'local-replay-work'
    if (proof['plan_records_replayed']!=200 or proof['qa_records_replayed']!=200
            or not proof['official_replay_totals_exact'] or proof['new_model_calls']!=0):
        raise ValueError('Actual complete independent replay required')
    if sha(base/'final.zip')!=proof['archive_sha256']:raise ValueError('Downloaded archive changed')
    manifest=load(original/'artifact-manifest.json')
    if len(manifest)!=proof['original_payloads_preserved']:raise ValueError('Archive coverage differs')
    for name,h in manifest.items():
        if sha(original/name)!=h:raise ValueError('Original payload changed '+name)
    if sha(work/'paired-report.json')!=proof['paired_report_sha256']:raise ValueError('Paired report changed')
    report=load(work/'paired-report.json');samples=load(original/'original/samples.json')
    cpu=load(original/'cpu-preflight.json')
    if len(samples)!=100 or cpu['samples_hash']!=report['samples_hash']:raise ValueError('Source coverage differs')
    cases=[json.loads(line) for line in (work/'paired-cases.jsonl').read_text(encoding='utf-8').splitlines()]
    scores={(r['arm'],r['id']):r['score'] for r in cases}
    if len(cases)!=200 or len(scores)!=200:raise ValueError('Paired scores incomplete or duplicated')
    previews={r['id']:r for r in map(json.loads,(original/'cpu-cases.jsonl').read_text(encoding='utf-8').splitlines())}
    rows=[];costs={};changes=[]
    for arm in ('original','selected'):
        records=[load(original/arm/'results'/f'{i:03d}.json') for i in range(100)]
        costs[arm]=nonoverlap_cost(records)
        for sample,r in zip(samples,records):
            prep,pred=r['preparation'],r['prediction']
            if pred['id']!=sample['id']:raise ValueError('Prediction order differs')
            initial=previews[sample['id']]['arms']['original'][0]['tokens']
            messages=pred.get('initial_messages')
            payload=json.loads(messages[1]['content']) if messages else {}
            rows.append({'arm':arm,'id':sample['id'],'table_id':sample['table_id'],
                'original_first_plan_tokens':initial,'original_initial_over3584':initial>3584,
                'score':scores[arm,sample['id']],'prepared':prep['status']=='prepared','qa_ok':pred['status']=='ok',
                'input_context_overflows':pred['metrics']['input_context_overflow'],
                'empty_qa_evidence_flag':payload.get('empty_result') is True,
                'empty_flag_is_not_proof_of_wrong_answer_or_invalid_zero':True})
    indexed={(r['arm'],r['id']):r for r in rows}
    for s in samples:
        a,b=indexed['original',s['id']],indexed['selected',s['id']]
        if a['score']!=b['score']:changes.append({'id':s['id'],'old_score':a['score'],'new_score':b['score'],
            'original_initial_over3584':a['original_initial_over3584'],'candidate_empty_qa_evidence':b['empty_qa_evidence_flag']})
    subgroups={}
    for over in (False,True):
        ids=[s['id'] for s in samples if indexed['original',s['id']]['original_initial_over3584']==over]
        subgroups['original_initial_over3584' if over else 'original_initial_within3584']={
            'n':len(ids),'scores':{arm:sum(scores[arm,i] for i in ids) for arm in ('original','selected')},
            'scope':'descriptive budget-defined subgroup; not a new selection/adoption endpoint'}
    result={'costs':costs,'budget_subgroups':subgroups,'corrected':sum(c['new_score']>c['old_score'] for c in changes),
        'regressed':sum(c['new_score']<c['old_score'] for c in changes),'changes':changes,
        'empty_evidence_answer_matches':{arm:sum(r['arm']==arm and r['score']==1 and r['empty_qa_evidence_flag'] for r in rows) for arm in ('original','selected')},
        'empty_matches_not_approved_for_training':True,'primary_report_unchanged':True,'new_model_generations':0,
        'source_archive_sha256':proof['archive_sha256'],'source_paired_report_sha256':proof['paired_report_sha256']}
    target.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (base/'budget-diagnostic-cases.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf-8')
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',type=Path,required=True)
    print(json.dumps(analyze(p.parse_args().base),ensure_ascii=False))
