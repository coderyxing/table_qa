"""核对既有100尝试的声明失败原因，测新候选首请求；不修旧输出或生成答案。"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from tableqa.data import digest
from tableqa.domain_supervision import require
from tableqa.role_declarations import strict_object
from tableqa.role_scope_schema_v2 import request as old_request
from tableqa.clause_collection import request,parse,planning_messages
from scripts.run_accuracy_study import cfg


def audit(archive,output,tokenizer_path=None):
    require(not output.exists(),'Existing audit; do not overwrite')
    load=lambda p:json.loads(p.read_text(encoding='utf-8'))
    files=load(archive/'archive-manifest.json')['files']
    for name,expected in files.items():
        require(hashlib.sha256((archive/name).read_bytes()).hexdigest()==expected,'Archived input changed: '+name)
    samples=load(archive/'samples.json');protocol=load(archive/'protocol.json')
    require(len(samples)==100 and digest(samples)==protocol['samples_hash'],'Original source coverage differs')
    tokenizer=None
    if tokenizer_path is not None:
        from transformers import AutoTokenizer
        tokenizer=AutoTokenizer.from_pretrained(tokenizer_path,local_files_only=True)
        if tokenizer.chat_template is None:tokenizer.chat_template=(tokenizer_path/'chat_template.jinja').read_text(encoding='utf-8')
    missing=[];terminal=Counter();attempts=Counter();requests=[]
    for i,sample in enumerate(samples):
        record=load(archive/'results'/f'{i:03}.json')
        require(record['id']==sample['id'],'Original record source differs')
        entries=[e for e in record['generation_trace'] if e['phase']=='declaration']
        require(entries and entries[0]['messages']==old_request(sample)['messages'],'Old request changed')
        if not (record.get('declaration') or {}).get('conditions'):
            terminal[(record.get('failure') or {}).get('message','unknown')]+=1
            cases=[]
            for entry in entries:
                response=entry['response'];category='backend_failure';json_complete=False
                if response is not None:
                    attempts['responses']+=1;attempts['output_limit_hit']+=int(response.get('output_limit_hit',False))
                    try:
                        strict_object(response['text']);json_complete=True;category='complete_json_rejected_by_old_validation'
                    except (ValueError,TypeError) as exc:
                        category='incomplete_or_invalid_json_at_limit' if response.get('output_limit_hit') else 'incomplete_or_invalid_json'
                else:attempts['backend_failures']+=1
                attempts[category]+=1
                cases.append({'category':category,'complete_json':json_complete,'old_error':entry['error'],
                              'output_tokens':response.get('output_tokens') if response else None,
                              'response_sha256':digest(response)})
            missing.append({'id':sample['id'],'terminal_failure':record['failure'],'attempts':cases,
                            'semantic_cause':'unverified; mechanical classification only'})
        req=request(sample)
        # 仅用于固定路径输入预算见证；整句不是“模型已正确抽全条件”的断言。
        fixture={'conditions':[sample['question']],'unresolved':False,'issues':[]}
        declaration=parse(sample,json.dumps(fixture,ensure_ascii=False),req['binding'])
        plan=planning_messages(sample,declaration,cfg())
        row={'id':sample['id'],'condition_messages_hash':digest(req['messages']),
             'plan_fixture_messages_hash':digest(plan),'fixture':'researcher whole-question quote; not model extraction'}
        if tokenizer is not None:
            for prefix,messages in [('conditions',req['messages']),('plan_fixture',plan)]:
                ids=tokenizer.apply_chat_template(messages,tokenize=True,add_generation_prompt=True)
                row[prefix+'_tokens']=len(ids);row[prefix+'_ids_hash']=digest(ids)
        requests.append(row)
    report={'passed':True,'original_attempts':100,'missing_conditions':len(missing),'old_requests_preserved':100,
            'terminal_failure_counts':dict(terminal),'missing_source_attempt_counts':dict(attempts),
            'missing_source_cases':missing,'request_preflight':requests,'archived_files_verified':len(files),
            'new_generation':False,'semantic_approved':0,'model_accuracy':None,'future_output_tokens':None}
    if tokenizer is not None:
        report['tokens']={p:{'max_input':max(r[p+'_tokens'] for r in requests),
                            'input_overflow':sum(r[p+'_tokens']>3584 for r in requests)} for p in ['conditions','plan_fixture']}
    output.mkdir(parents=True);(output/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:report[k] for k in ['original_attempts','missing_conditions','terminal_failure_counts','missing_source_attempt_counts','new_generation']},ensure_ascii=False))
    return report


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--archive',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--tokenizer',type=Path)
    a=p.parse_args();audit(a.archive,a.output,a.tokenizer)
