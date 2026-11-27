"""配对试跑的离线诊断及方法隐藏审阅包；不计算答案准确率、不调用模型。"""
import argparse
from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import random
import zipfile

from tableqa.data import digest

ARMS=('component','row_structure')


def require(condition,message):
    if not condition:raise ValueError(message)


def index_pairs(sources,records,proposal):
    ids=[r['public_sample']['id'] for r in sources]
    require(len(set(ids))==len(ids) and set(records)==set(ARMS),'Invalid paired source coverage')
    result={}
    for arm in ARMS:
        rows=records[arm];require(len(rows)==len(ids),'Failed questions must not be dropped')
        require([r['id'] for r in rows]==ids and len({r['id'] for r in rows})==len(ids),'Paired IDs/order changed')
        for source,row in zip(sources,rows):
            require(row['sample_hash']==digest(source['public_sample']),'Source binding differs')
            require(row['arm']==row['plan_variant']==arm and row['method']==proposal['arm_methods'][arm]
                    and row['feedback_version']==proposal['feedback_version'],'Mixed pair configuration')
        result[arm]=rows
    return result


def qa_payload(record):
    entries=[e for e in record['generation_trace'] if e['phase']=='qa']
    return json.loads(entries[0]['messages'][1]['content']) if entries else None


def prepared(record):
    trace=record['execution_trace']
    return bool(trace and trace[-1]['after'].get('abstracts_ready'))


def summarize(sources,records,proposal):
    records=index_pairs(sources,records,proposal);arms={};cases=[]
    for arm,rows in records.items():
        costs={key:(None if any(r['metrics'].get(key) is None for r in rows)
                    else sum(r['metrics'][key] for r in rows))
               for key in ['model_calls','repairs','input_tokens','output_tokens','model_seconds']}
        payloads=[qa_payload(r) for r in rows]
        arms[arm]={'n':len(rows),'statuses':dict(Counter(r['status'] for r in rows)),
                   'prepared_questions':sum(prepared(r) for r in rows),
                   'qa_called_questions':sum(p is not None for p in payloads),
                   'qa_empty_evidence_questions':sum(p is not None and not p.get('evidence',{}).get('rows',[]) for p in payloads),
                   'context_failures':sum((r['failure'] or {}).get('type')=='ContextLimitError' for r in rows),
                   'failure_messages':dict(Counter(r['failure']['message'] for r in rows if r['failure'])),
                   'costs':costs,'answer_accuracy':None,'human_factual_consistency':None}
    transitions=Counter();changes=0
    for source,a,b in zip(sources,records[ARMS[0]],records[ARMS[1]]):
        flags=(a['status']=='ok',b['status']=='ok')
        category={(True,True):'both_qa_complete',(True,False):'control_only_qa_complete',
                  (False,True):'candidate_only_qa_complete',(False,False):'both_failed'}[flags]
        transitions[category]+=1
        changed=all(flags) and a['answer']!=b['answer'];changes+=int(changed)
        cases.append({'source_id':source['public_sample']['id'],'transition':category,
                      'both_complete_answer_text_changed':changed,
                      'record_hashes':{ARMS[0]:digest(a),ARMS[1]:digest(b)},'semantic_judgment':None})
    return {'n':len(sources),'arms':arms,'qa_completion_transitions':dict(transitions),
            'both_complete_answer_text_changes':changes,'cases':cases,'new_model_calls':0,
            'scope':'paired train diagnostic; completion and answer changes are not accuracy',
            'accuracy_improvement_proven':False,'cost_interpretation':'shared-host backend time; not isolated E2E comparison'}


def blind_cases(sources,records,proposal,seed=2092):
    records=index_pairs(sources,records,proposal)
    order=list(range(len(sources)));rng=random.Random(seed);rng.shuffle(order)
    cases=[];labels=[];private=[]
    for number,i in enumerate(order):
        sample=sources[i]['public_sample'];case_id=f'RSP-{number+1:03d}'
        case={'case_id':case_id,'question':sample['question'],'table_title':sample.get('title',''),
              'table':deepcopy(sample['table'])}
        if sample.get('section_title'):case['section_title']=sample['section_title']
        mapping={'case_id':case_id,'source_id':sample['id'],'sample_hash':digest(sample)}
        label={'case_id':case_id,'review_complete':False,'human_reviewer':None,'signed_at':None}
        pair=[(arm,records[arm][i]) for arm in ARMS]
        if rng.getrandbits(1):pair.reverse()
        for name,(arm,record) in zip(['A','B'],pair):
            answer=record['answer'] if record['status']=='ok' else None
            require(answer is None or isinstance(answer,str) and answer.strip(),'Malformed completed answer')
            payload=qa_payload(record)
            case[name]={'answer':answer,'evidence':deepcopy(payload.get('evidence')) if payload else None,
                        'computations':deepcopy(payload.get('computations',[])) if payload else []}
            label[name]={'answer_supported':None,'range_supported':None,'added_facts':[],
                         'omitted_facts':[],'numeric_entity_issues':[]}
            mapping[name]={'arm':arm,'record_hash':digest(record),'status':record['status']}
        mapping['public_case_hash']=digest(case)
        cases.append(case);labels.append(label);private.append(mapping)
    return cases,labels,private


def main(args):
    root=args.root.resolve();proposal=json.loads((root/'proposal.json').read_text(encoding='utf-8'))
    sources=json.loads((root/'public-samples.json').read_text(encoding='utf-8'))
    input_dir=root/('cpu-smoke' if args.synthetic else 'results')
    replay=root/('cpu-smoke/verification.json' if args.synthetic else 'independent-replay.json')
    checked=json.loads(replay.read_text(encoding='utf-8'))
    require(checked['records']==40 and all(r['complete_replay'] for r in checked['arms'].values()),'Complete replay required first')
    records={arm:[json.loads((input_dir/arm/f'{i:02d}.json').read_text(encoding='utf-8')) for i in range(20)] for arm in ARMS}
    require(checked.get('proposal_hash')==proposal['proposal_hash'] and
            checked.get('record_hashes')=={arm:[digest(record) for record in rows] for arm,rows in records.items()},
            'Records differ from independently replayed data')
    output=root/('analysis-preview' if args.synthetic else 'diagnostic')
    require(not output.exists(),'Preserve existing pair diagnostics')
    output.mkdir();report=summarize(sources,records,proposal)
    report['scope']='CPU synthetic analysis preview only' if args.synthetic else report['scope']
    (output/'summary.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    if not args.synthetic:
        cases,labels,private=blind_cases(sources,records,proposal)
        for name,value in [('cases.json',cases),('human-labels.json',labels),('private-mapping.json',private)]:
            (output/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        (output/'review-instructions.md').write_text('仅据原表、题目、实际证据检查答案及范围。A/B方法随机隐藏；null表示未产生合法答案，仍纳入清单。不要以文本变化判定改善。human-labels全部待填，空问题列表不代表通过；真人审核者与签认时间均未填写时，不得报告人工事实一致性。私有映射不得发给盲审者。\n',encoding='utf-8')
        public_names=['cases.json','human-labels.json','review-instructions.md']
        manifest={name:hashlib.sha256((output/name).read_bytes()).hexdigest() for name in public_names}
        with zipfile.ZipFile(output/'reviewer-package.zip','w',zipfile.ZIP_DEFLATED) as z:
            for name in public_names:z.write(output/name,name)
            z.writestr('manifest.json',json.dumps(manifest,indent=2))
        with zipfile.ZipFile(output/'reviewer-package.zip') as z:
            require(set(z.namelist())==set(public_names)|{'manifest.json'},'Private mapping leaked into review package')
            for name,sha in manifest.items():require(hashlib.sha256(z.read(name)).hexdigest()==sha,'Review archive readback failed')
    print(json.dumps({k:report[k] for k in ['n','scope','qa_completion_transitions','accuracy_improvement_proven']}))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--synthetic',action='store_true');main(parser.parse_args())
