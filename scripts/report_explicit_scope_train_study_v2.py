"""终态train100的全分母诊断；答案弱命中不是链语义审核或训练批准。"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path


def summarize(samples,records):
    if len(samples)!=len(records):raise ValueError('Full source denominator required')
    keys=[(s['dataset'],s['id']) for s in samples]
    if len(keys)!=len(set(keys)):raise ValueError('Duplicate source questions')
    statuses=Counter();stages=Counter();reasons=Counter();phase_calls=Counter();phase_repairs=Counter()
    weak=0;attempts=0;returned=[];no_response=0;limited=0;limited_accepted=0;conflicts=[];first_present=Counter()
    for sample,row in zip(samples,records):
        if (row['dataset'],row['id'])!=(sample['dataset'],sample['id']):raise ValueError('Prediction source mismatch')
        if sample['dataset']!='tabfact' or sample['split']!='train' or type(sample['reference']) is not int:
            raise ValueError('Only official train verification sources supported')
        if row.get('training_approved') is not False:raise ValueError('No automatic training approval allowed')
        metrics=row['metrics'];trace=row['generation_trace']
        if metrics['model_calls']!=len(trace) or not 0<=metrics['repairs']<=1 or len(trace)>4:
            raise ValueError('Shared repair/call ledger mismatch')
        observed=Counter(e['phase'] for e in trace)
        if dict(observed)!=metrics['phase_calls']:raise ValueError('Phase ledger mismatch')
        statuses[row['status']]+=1;attempts+=len(trace)
        if row['status']=='ok':
            if type(row['answer']) is not int or row['answer'] not in (0,1):raise ValueError('Invalid final label')
            weak+=row['answer']==sample['reference']
        else:
            stages[row['failure_stage']]+=1;reasons[row['failure']['type']+': '+row['failure']['message']]+=1
        for phase in ('declaration','plan','qa'):
            entries=[e for e in trace if e['phase']==phase]
            phase_calls[phase]+=len(entries);phase_repairs[phase]+=max(0,len(entries)-1)
            if entries and entries[0]['response'] is not None:first_present[phase]+=1
        for event in trace:
            response=event['response']
            if response is None:no_response+=1;continue
            returned.append(response)
            if response.get('output_limit_hit'):
                limited+=1;limited_accepted+=bool(event['accepted'])
        check=row.get('qa_verification')
        if check and not check['accepted'] and check['predicted_label']==sample['reference']:
            conflicts.append({'dataset':sample['dataset'],'id':sample['id'],
                'evaluated_qa_label':check['predicted_label'],'declared_assertion_value':check['declared_assertion_value'],
                'meaning':'last evaluated QA label matches reference but disagrees with declared assertion; legal plan not proven'})
    totals={}
    for field in ('input_tokens','output_tokens','model_seconds','execute_seconds','verify_seconds','total_seconds'):
        values=[r['metrics'].get(field) for r in records]
        totals[field]=sum(values) if all(v is not None for v in values) else None
    returned_tokens={field:sum(r[field] for r in returned) if all(type(r.get(field)) is int for r in returned) else None
                     for field in ('input_tokens','output_tokens')}
    n=len(samples)
    result={'questions':n,'unique_source_questions':len(set(keys)),'status_counts':dict(statuses),
        'failure_stages':dict(stages),'failure_reasons':dict(reasons),'attempts':attempts,'responses_returned':len(returned),
        'backend_no_response_attempts':no_response,'phase_calls':dict(phase_calls),'phase_extra_attempts':dict(phase_repairs),
        'sources_with_first_return_by_phase':dict(first_present),'weak_answer_matches':weak,
        'weak_answer_rate':weak/n if n else None,'qualified_trace_upper_bound':weak,
        'semantic_qualified_traces_approved':0,'human_semantic_review_complete':False,
        'expansion_gate':'fails_even_weak_upper_bound' if n and weak/n<.7 else 'pending_semantic_review',
        'output_limit_marked_responses':limited,'marked_but_mechanically_accepted_responses':limited_accepted,
        'qa_reference_assertion_disagreements':conflicts,'all_attempt_token_and_time_totals':totals,
        'returned_response_token_totals_only':returned_tokens,
        'cost_scope':'excludes model loading and archive writes; model_seconds is backend wall time, not pure GPU time',
        'false_rejection_rate':None,'false_allowance_rate':None,'training_approved':False,
        'accuracy_improvement_proven':False,'new_model_calls_by_reporter':0}
    return result


def run(execution,output):
    if output.exists():raise FileExistsError(output)
    proof=json.loads((execution/'local-independent-replay.json').read_text(encoding='utf-8'))
    if proof['records_independently_replayed']!=100 or proof.get('official_sources_independently_rebuilt')!=100:
        raise ValueError('Actual complete local token/execution and official source replay required')
    root=execution/'final-verified'
    manifest=json.loads((root/'archive-manifest.json').read_text(encoding='utf-8'))['files']
    for name,expected in manifest.items():
        if hashlib.sha256((root/name).read_bytes()).hexdigest()!=expected:raise ValueError('Original SHA changed: '+name)
    terminal=json.loads((root/'terminal-status.json').read_text(encoding='utf-8'))
    from scripts.run_explicit_scope_train_study_v2 import terminal_phase
    from tableqa.data import digest
    protocol=json.loads((root/'protocol.json').read_text(encoding='utf-8'));body=dict(protocol);expected=body.pop('protocol_hash')
    if digest(body)!=expected:raise ValueError('Report study protocol changed')
    if terminal.get('phase')!=terminal_phase(protocol) or terminal.get('exit_code')!=0:raise ValueError('Successful terminal required')
    samples=json.loads((root/'samples.json').read_text(encoding='utf-8'))
    records=[json.loads((root/'results'/f'{i:03d}.json').read_text(encoding='utf-8')) for i in range(100)]
    report=summarize(samples,records)
    if report['weak_answer_matches']!=proof['replay']['weak_answer_matches']:raise ValueError('Independent counts differ')
    report['archive_sha256']=proof['archive_sha256']
    output.mkdir(parents=True)
    (output/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    page=['# 角色train100可行性诊断','',
          f"全分母100题；成功执行{report['status_counts'].get('ok',0)}题，答案弱命中{report['weak_answer_matches']}题。",
          '没有同源端到端基线；不报告提升，不与历史开发/确认分数直接比较。弱命中不等于语义正确链。','',
          '|失败阶段|题数|','|---|---:|']
    page += [f'|{key}|{value}|' for key,value in report['failure_stages'].items()]
    page += ['',f"扩采门槛：{report['expansion_gate']}；自动训练批准：False。",
             '缺少独立语义合法性分母，误拒率和错误放行率均为null。',
             'Token未知保持null，已返回响应的Token另列，不能冒充全部尝试成本。详JSON逐类统计。']
    (output/'report.md').write_text('\n'.join(page)+'\n',encoding='utf-8')
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execution',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();print(json.dumps(run(args.execution,args.output),ensure_ascii=False))
