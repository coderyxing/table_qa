"""核对已归档L4采集数据的阶段/探查/修复覆盖，不重新评分或批准训练。"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from tableqa.data import digest
from tableqa.inference import parse


def record_key(row):
    return digest([row['dataset'],row['id'],row['stage'],row['messages'],parse(row['target'])])


def audit(trajectories, records):
    """每条监督必须精确来自同题已接受的可见事件，不能只按记录数推断覆盖。"""
    keys=[(r['dataset'],r['id']) for r in trajectories]
    if len(keys)!=len(set(keys)):raise ValueError('Duplicate trajectory sources')
    expected=[];cases=[]
    for row in trajectories:
        if row['dataset']!='databench' or row['group']!='L4' or row['ablation']!='none':
            raise ValueError('Only original DataBench L4 collection supported')
        feedback_records=0;probe_records=0;stages=Counter()
        for event in row['trace']:
            if not event['accepted']:continue
            phase=event['phase']
            if phase not in {'view','plan','read'}:raise ValueError('Unknown supervision phase')
            messages=event['messages'];target=event['response']['text']
            expected.append({'dataset':row['dataset'],'id':row['id'],'stage':phase,
                             'messages':messages,'target':target})
            public=json.loads(messages[-1]['content']);output=parse(target)
            feedback_records+=bool(public.get('feedback'))
            probe_records+=isinstance(output,dict) and 'probe' in output
            stages[phase]+=1
        cases.append({'dataset':row['dataset'],'id':row['id'],'stage_counts':dict(stages),
            'accepted_feedback_records':feedback_records,'accepted_probe_targets':probe_records,
            'reported_repairs':row['metrics']['repairs'],'reported_probes':row['metrics']['probes']})
    if Counter(map(record_key,expected))!=Counter(map(record_key,records)):
        raise ValueError('Supervision differs from accepted visible events')
    for row in records:
        if row['split']!='train' or row['kind']!=('answer' if row['stage']=='read' else 'block'):
            raise ValueError('Training split/kind changed')
    n=len(trajectories)
    result={'unique_trajectory_sources':n,'supervision_records':len(records),
        'stage_counts':dict(Counter(r['stage'] for r in records)),
        'probe_sources':sum(c['reported_probes']>0 for c in cases),
        'repair_sources':sum(c['reported_repairs']>0 for c in cases),
        'sources_with_accepted_feedback':sum(c['accepted_feedback_records']>0 for c in cases),
        'accepted_feedback_records':sum(c['accepted_feedback_records'] for c in cases),
        'accepted_probe_targets':sum(c['accepted_probe_targets'] for c in cases),
        'accepted_event_binding_verified':True,'new_model_calls':0,'new_training':False,
        'semantic_human_review_complete':False,'formal_L0_L4_complete':False,
        'automatic_training_approval':False}
    result['probe_source_fraction']=result['probe_sources']/n if n else None
    result['repair_source_fraction']=result['repair_sources']/n if n else None
    return result,cases


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    if args.output.exists():raise FileExistsError(args.output)
    manifest=json.loads((args.archive/'archive-manifest.json').read_text(encoding='utf-8'))['files']
    files=['run/accepted-trajectories.jsonl','run/records.jsonl','run/training-record-budget.json',
           'run/verification-1794392382438133649/report.json']
    sources={}
    for name in files:
        actual=hashlib.sha256((args.archive/name).read_bytes()).hexdigest()
        if actual!=manifest[name]:raise ValueError('Original archive SHA differs: '+name)
        sources[name]=actual
    def read(name):return [json.loads(x) for x in (args.archive/name).read_text(encoding='utf-8').splitlines()]
    result,cases=audit(read(files[0]),read(files[1]))
    verification=json.loads((args.archive/files[3]).read_text(encoding='utf-8'))
    if result['unique_trajectory_sources']!=verification['accepted_unique_trajectories'] or result['supervision_records']!=verification['supervision_records']:
        raise ValueError('Historical collection report counts differ')
    result.update(source_sha256=sources,historical_attempts=verification['attempted'],
                  historical_replay_ok=verification['replay_ok'])
    args.output.mkdir(parents=True)
    (args.output/'report.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (args.output/'cases.jsonl').write_text(''.join(json.dumps(c,ensure_ascii=False)+'\n' for c in cases),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False))
