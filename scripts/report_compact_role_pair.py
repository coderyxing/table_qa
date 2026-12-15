"""完整归档及本地200条独立重放后才报告配对结果；禁止读取运行中成绩。

从归档冻结的expanded/source导入统计与单臂报告库，避免工作区迭代覆盖
运行版本。弱答案命中仍不等于合法轨迹，未人工审核不报告误拒率。
"""
import argparse
import hashlib
import json
from pathlib import Path


def run(execution,output):
    if output.exists():raise FileExistsError(output)
    proof=json.loads((execution/'local-independent-replay.json').read_text(encoding='utf-8'))
    if (proof['records_independently_replayed']!=200 or proof['official_sources_independently_rebuilt']!=100 or
            not proof['actual_token_decode_messages_execution_verified'] or
            not proof['fixed_hash_selection_locally_reproduced']):
        raise ValueError('Actual complete local independent replay required')
    root=execution/'final-verified'
    manifest=json.loads((root/'archive-manifest.json').read_text())['files']
    for name,expected in manifest.items():
        if hashlib.sha256((root/name).read_bytes()).hexdigest()!=expected:raise ValueError('Original SHA changed: '+name)
    from scripts.report_role_train_study import summarize
    from scripts.run_compact_role_pair import bootstrap, ARMS
    from tableqa.clustered import paired_accuracy
    for function in (summarize,bootstrap,paired_accuracy):
        if not Path(function.__code__.co_filename).resolve().is_relative_to((root/'expanded/source').resolve()):
            raise ValueError('Run with archived expanded/source on PYTHONPATH, outside workspace cwd')
    protocol=bootstrap(root)
    terminal=json.loads((root/'terminal-status.json').read_text())
    if terminal['phase']!='compact_role_pair200_replayed' or terminal['exit_code']!=0:
        raise ValueError('Actual paired terminal required')
    samples=json.loads((root/'expanded/samples.json').read_text());reports={};scores={};cases=[]
    for arm in ARMS:
        directory=root/arm/'results'
        if {p.name for p in directory.glob('*.json')}!={f'{i:03d}.json' for i in range(100)}:
            raise ValueError('Exact full denominator required')
        records=[json.loads((directory/f'{i:03d}.json').read_text()) for i in range(100)]
        reports[arm]=summarize(samples,records)
        if reports[arm]['weak_answer_matches']!=proof['arms'][arm]['weak_answer_matches']:
            raise ValueError('Independent count differs')
        scores[arm]=[int(r['status']=='ok' and r['answer']==s['reference']) for s,r in zip(samples,records)]
        for sample,record,score in zip(samples,records,scores[arm]):
            declarations=[e for e in record['generation_trace'] if e['phase']=='declaration']
            cases.append({'arm':arm,'id':sample['id'],'table_id':sample['table_id'],'weak_match':score,
                          'status':record['status'],'failure_stage':record['failure_stage'],
                          'declaration_accepted':any(e['accepted'] for e in declarations),
                          'declaration_output_limit_marked':sum(bool(e['response'] and e['response'].get('output_limit_hit'))
                                                                 for e in declarations),
                          'attempts':record['metrics']['model_calls']})
    attempts=sum(r['attempts'] for r in reports.values())
    if attempts!=terminal['attempts'] or attempts>800:raise ValueError('Pair attempt budget differs')
    report={'protocol_hash':protocol['protocol_hash'],'archive_sha256':proof['archive_sha256'],
            'scope':'same new official train100; feasibility, not dev/confirmation/test generalization',
            'arms':reports,'paired_weak_answer_match':paired_accuracy(samples,scores['expanded'],scores['compact_ranges']),
            'attempts':attempts,'maximum_attempts':800,'training_approved':False,'default_changed':False,
            'false_rejection_rate':None,'false_allowance_rate':None,'human_semantic_review_complete':False,
            'effect':'transport protocol plus its explicit instructions; cannot attribute entirely to ranges',
            'new_model_calls':0}
    output.mkdir(parents=True)
    (output/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (output/'cases.jsonl').write_text(''.join(json.dumps(c,ensure_ascii=False)+'\n' for c in cases),encoding='utf-8')
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execution',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();print(json.dumps(run(args.execution.resolve(),args.output.resolve()),ensure_ascii=False))
