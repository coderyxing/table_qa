"""固定共同train100的真实首次请求检查，不生成回答、不执行原表SQL。

从predict_longtable截取实际消息；超限请求也由实际tokenizer调用记录，
不能通过重新写一套模板绕过预算。只证明首次请求，不证明后续探查、
反馈、读出或完整原表长度分类。替身StopIteration不作为模型失败分数。
"""
import argparse
from copy import deepcopy
import gc
import hashlib
import json
from pathlib import Path

from tableqa.data import digest
from tableqa.longtable import Protocol, predict_longtable, INPUT_LIMIT

VARIANTS={name:Protocol(name) for name in ('L0','L1','L2','L3','L4')}
VARIANTS.update({name:Protocol('L4',name.removeprefix('L4_')) for name in
                 ('L4_no_probe','L4_generic_feedback','L4_no_repair_training')})


class InputTokenizer:
    """观察预算检查本身使用的真实模板及IDs，不改变底层tokenizer。"""
    def __init__(self,tokenizer):self.tokenizer=tokenizer;self.requests=[]
    def encode(self,*args,**kwargs):return self.tokenizer.encode(*args,**kwargs)
    def apply_chat_template(self,messages,**kwargs):
        ids=self.tokenizer.apply_chat_template(messages,**kwargs)
        if kwargs!={'tokenize':True,'add_generation_prompt':True}:
            raise ValueError('Unexpected actual input template options')
        self.requests.append({'messages':deepcopy(messages),'input_token_ids':list(ids)})
        return ids


def first_request(sample,student_tokenizer,teacher_tokenizer,protocol):
    student=InputTokenizer(student_tokenizer)
    class StopBeforeGeneration:
        calls=0
        def generate(self,messages):
            self.calls+=1
            if not student.requests or student.requests[-1]['messages']!=messages:
                raise ValueError('Actual backend and budget messages differ')
            raise StopIteration('CPU_FIRST_REQUEST_ONLY')
    backend=StopBeforeGeneration()
    result=predict_longtable(sample,backend,student,protocol)
    if len(student.requests)!=1:raise ValueError('Exactly one real first request expected')
    entry=student.requests[0];n=len(entry['input_token_ids']);blocked=n>INPUT_LIMIT
    if (backend.calls!=int(not blocked) or result['metrics']['model_calls']!=backend.calls or
            result['failure']['code']!=('ContextLimitError' if blocked else 'StopIteration') or result['trace'] or
            result['metrics']['cpu_setup_seconds']!=0 or result['metrics']['cpu_query_seconds']!=0 or
            result['metrics']['cpu_probe_seconds']!=0):
        raise ValueError('First-request-only CPU boundary differs')
    teacher_ids=teacher_tokenizer.apply_chat_template(entry['messages'],tokenize=True,add_generation_prompt=True)
    return {'id':sample['id'],'table_id':sample['table_id'],'group':protocol.group,'ablation':protocol.ablation,
        'phase':json.loads(entry['messages'][1]['content'])['phase'],**entry,
        'teacher_input_token_ids':list(teacher_ids),'student_input_tokens':n,'teacher_input_tokens':len(teacher_ids),
        'student_input_over3584':blocked,'teacher_input_over3584':len(teacher_ids)>INPUT_LIMIT,
        'synthetic_backend_interruptions':backend.calls,'real_model_calls':0,'sql_executed':False}


def preflight(workspace,sources,audit,tables,output,parent_input_manifest):
    from transformers import AutoTokenizer
    from tableqa.chapter4 import load_parquet_table,original_path
    if output.exists():raise FileExistsError(output)
    expected_parent=json.loads(parent_input_manifest.read_text())
    if json.loads((audit/'input-sha256.json').read_text())!=expected_parent:
        raise ValueError('Parent raw-table audit identity changed')
    for name,expected in expected_parent.items():
        if hashlib.sha256((audit/name).read_bytes()).hexdigest()!=expected:
            raise ValueError('Parent raw-table audit input changed: '+name)
    selection=json.loads((sources/'report.json').read_text());samples=json.loads((sources/'samples.json').read_text())
    terminal=json.loads((audit/'terminal.json').read_text());raw=json.loads((audit/'report.json').read_text())
    if (terminal['phase']!='chapter4_source_tables_verified' or terminal['exit_code']!=0 or
            not raw['all_prepared_fingerprints_reproduced'] or any(raw['selected_eval_overlap'].values()) or
            digest(samples)!=selection['samples_hash'] or selection['samples_hash']!=raw['samples_hash'] or
            len(samples)!=100 or any(s['dataset']!='databench' or s['split']!='train' for s in samples)):
        raise ValueError('Complete raw-table isolation proof and frozen train100 required')
    identities=[{k:s[k] for k in ('dataset','split','id','table_id','table_fingerprint')} for s in samples]
    if digest(identities)!=raw['selected_identity_hash']:raise ValueError('Selected raw-table identities changed')
    tokenizers={};identities={}
    for role,name in (('student','qa-tokenizer'),('teacher','teacher-tokenizer')):
        cache=workspace/'runs/hitab-extension-20261117'/name
        identity=json.loads((cache/'verification.json').read_text())
        for filename,entry in identity['files'].items():
            if hashlib.sha256((cache/filename).read_bytes()).hexdigest()!=entry['sha256']:
                raise ValueError('Original tokenizer changed')
        tokenizers[role]=AutoTokenizer.from_pretrained(str(cache),local_files_only=True,trust_remote_code=False)
        identities[role]=identity
    records=[];current=None;matrix=None
    for index,sample in sorted(enumerate(samples),key=lambda pair:(pair[1]['table_id'],pair[0])):
        tid=sample['table_id']
        if current!=tid:
            matrix=None;gc.collect();path=original_path(tables,tid)
            if hashlib.sha256(path.read_bytes()).hexdigest()!=raw['actual_parquet_files'][tid]['sha256']:
                raise ValueError('Audited original Parquet changed')
            matrix=load_parquet_table(path);current=tid
        full={**sample,'table':matrix}
        for name,protocol in VARIANTS.items():
            entry=first_request(full,tokenizers['student'],tokenizers['teacher'],protocol)
            hidden={**full,'reference':'PRIVATE_CHANGED','highlighted_cells':[['PRIVATE']]}
            if first_request(hidden,tokenizers['student'],tokenizers['teacher'],protocol)!=entry:
                raise ValueError('Private supervision reached actual first request')
            records.append({'sample_index':index,'variant':name,**entry})
    groups={name:{'sources':100,'student_max_input':max(e['student_input_tokens'] for e in records if e['variant']==name),
        'student_over3584':sum(e['student_input_over3584'] for e in records if e['variant']==name),
        'teacher_max_input':max(e['teacher_input_tokens'] for e in records if e['variant']==name),
        'teacher_over3584':sum(e['teacher_input_over3584'] for e in records if e['variant']==name)} for name in VARIANTS}
    report={'samples_hash':digest(samples),'sources':100,'groups':groups,'first_request_records':len(records),
        'tokenizer_identities':identities,'real_model_calls':0,'sql_executed':False,'training_records_created':0,
        'subsequent_probe_repair_read_budget_verified':False,'complete_table_length_classification_verified':False,
        'automatic_training_approval':False,'records_hash':digest(records),
        'source_sha256':{name:hashlib.sha256((workspace/name).read_bytes()).hexdigest() for name in (
            'scripts/preflight_chapter4_first_requests.py','tableqa/longtable.py','tableqa/chapter4.py','tableqa/data.py')}}
    report['parent_audit_report_sha256']=hashlib.sha256((audit/'report.json').read_bytes()).hexdigest()
    report['parent_audit_input_sha256']=expected_parent
    output.mkdir(parents=True)
    for name,value in [('report',report),('records',records)]:
        (output/(name+'.json')).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'sources':100,'groups':groups,'real_model_calls':0},ensure_ascii=False))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('sources','audit','tables','output'):parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--parent-input-manifest',type=Path,required=True)
    args=parser.parse_args();preflight(Path(__file__).resolve().parents[1],args.sources,args.audit,args.tables,args.output,
                                     args.parent_input_manifest)
