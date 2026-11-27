"""完成后离线审计20题train试跑；执行成功不当作答案准确率。"""
import hashlib
import json
from pathlib import Path
from collections import Counter

from tableqa.data import digest
from tableqa.component_runtime import strict_object


def require(condition,message):
    if not condition:raise ValueError(message)


def main():
    workspace=Path(__file__).resolve().parents[1]
    parent=workspace/'runs/component-train-pilot-execution-20261119'
    root=parent/'final-verified'
    sources=json.loads((root/'public-samples.json').read_text(encoding='utf-8'))
    records=[json.loads((root/'results'/f'{i:02d}.json').read_text(encoding='utf-8')) for i in range(20)]
    require(len(sources)==20 and len({r['id'] for r in records})==20,'Missing/duplicate question')
    cases=[];phases=Counter();errors=Counter();attempted=0;attempted_questions=set();accepted_components=0;unchanged_repairs=0
    for source,record in zip(sources,records):
        sample=source['public_sample']
        require(record['id']==sample['id'] and record['sample_hash']==digest(sample),'Source binding changed')
        plans=[];qa=[]
        for entry in record['generation_trace']:
            phases[entry['phase']]+=1
            if entry['phase']=='qa':qa.append(entry);continue
            parsed=None
            try:parsed=strict_object(entry['response']['text'])
            except (ValueError,TypeError):pass
            ops=parsed.get('operations',[]) if isinstance(parsed,dict) else []
            components=[a['component'] for op in ops if isinstance(op,dict)
                        for a in op.get('aggregations',[]) if isinstance(a,dict) and 'component' in a]
            if components:attempted+=1;attempted_questions.add(record['id'])
            plans.append({'parsed':parsed,'components':components,'accepted':entry['accepted'],'error':entry['error']})
        if len(plans)==2 and plans[0]['parsed'] is not None and plans[0]['parsed']==plans[1]['parsed']:
            unchanged_repairs+=1
        if record['status']=='failed':
            message=record['failure']['message']
            category=('projection_dependency' if 'Projection removes' in message else
                      'numeric_parsing' if 'numeric value' in message else
                      'unsupported_component_parameter' if 'component delimiter' in message else 'other')
            errors[category]+=1
        else:category=None
        has_component=any('component' in a for op in record['operations'] for a in op.get('aggregations',[]))
        accepted_components+=int(has_component)
        payload=json.loads(qa[0]['messages'][1]['content']) if qa else {}
        evidence=payload.get('evidence')
        cases.append({'id':record['id'],'question':sample['question'],'public_table':sample['table'],
                      'record_sha256':hashlib.sha256((root/'results'/f'{len(cases):02d}.json').read_bytes()).hexdigest(),
                      'status':record['status'],'failure':record['failure'],'failure_category':category,
                      'teacher_attempts':plans,'accepted_operations':record['operations'],
                      'qa_evidence':evidence,'answer':record['answer'],
                      'empty_qa_evidence':not evidence.get('rows',[]) if evidence is not None else None,
                      'human_semantic_labels':None,'training_approved':False})
    totals={k:sum(r['metrics'][k] for r in records) for k in
            ['model_calls','repairs','input_tokens','output_tokens','model_seconds']}
    report={'n':20,'statuses':dict(Counter(r['status'] for r in records)),'final_failure_categories':dict(errors),
            'phase_calls':dict(phases),'component_attempts':attempted,
            'questions_attempting_component':sorted(attempted_questions),'completed_plans_using_component':accepted_components,
            'qa_completed_with_empty_evidence':sum(c['empty_qa_evidence'] is True for c in cases),
            'identical_json_after_repair':unchanged_repairs,'costs':totals,
            'answer_accuracy':None,'human_factual_consistency':None,'new_model_calls':0,
            'scope':'posthoc original train pilot diagnostic; no baseline/effect/accuracy claim','cases':cases}
    output=parent/'diagnostic';output.mkdir(exist_ok=True)
    (output/'audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k!='cases'},ensure_ascii=False))


if __name__=='__main__':main()
