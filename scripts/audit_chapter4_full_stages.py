"""共同train100的完整状态机CPU验收，不生成教师轨迹或问答分数。

查询固定为count(*)，与原题意无关；只能验证原表执行、阶段和预算。
三类消融使用真实协议，强制探查/修复只是能力见证，不是自然触发率。
"""
import argparse
from collections import Counter
import gc
import hashlib
import json
import os
from pathlib import Path
import sys
import time


def scenarios(width):
    from tableqa.longtable import Protocol
    view={'columns':[f'c{i}' for i in range(min(width,8))],'strategy':'head'}
    plan={'plan':{'filters':[],'by':[],'select':[{'fn':'count'}]}}
    read={'result_id':'result','format':'scalar','index':0}
    bad={'plan':{'filters':[],'by':[],'select':[{'column':f'c{width}'}]}}
    probe={'probe':{'column':'c0','filters':[]}}
    result={}
    for name in ('L0','L1','L2','L3','L4'):
        replies=([{'answer':'CPU_FIXTURE'}] if name=='L0' else
                 [plan,read] if name in ('L1','L2') else [view,plan,read])
        result[name]=(Protocol(name),replies)
    for ablation in ('no_probe','generic_feedback','no_repair_training'):
        result['L4_'+ablation]=(Protocol('L4',ablation),[view,plan,read])
    result['L4_probe_repair']=(Protocol('L4'),[view,probe,bad,plan,read])
    result['L4_generic_repair']=(Protocol('L4','generic_feedback'),[view,bad,plan,read])
    result['L4_no_repair_training_probe_repair']=(Protocol('L4','no_repair_training'),[view,probe,bad,plan,read])
    result['L4_no_probe_forced_repair']=(Protocol('L4','no_probe'),[view,probe,plan,read])
    return result


def run_case(sample,student,teacher,protocol,replies):
    """原入口执行后再从原表重放，未捕获的执行器异常也单列保留。"""
    from copy import deepcopy
    from tableqa.longtable import predict_longtable,dump
    from tableqa.models import ContextLimitError
    class Backend:
        def __init__(self):self.replies=iter(replies);self.history=[]
        def generate(self,messages):
            ids=teacher.apply_chat_template(messages,tokenize=True,add_generation_prompt=True)
            entry={'messages':deepcopy(messages),'response':None}
            self.history.append(entry)
            if len(ids)>3584:
                entry['context_failure']=[len(ids),3584]
                raise ContextLimitError(len(ids),3584)
            value=next(self.replies);text=value if isinstance(value,str) else dump(value)
            output=teacher.encode(text,add_special_tokens=False)
            response={'text':text,'raw_text':text,'input_token_ids':list(ids),'output_token_ids':list(output),
                'student_input_token_ids':list(student.apply_chat_template(messages,tokenize=True,add_generation_prompt=True)),
                'input_tokens':len(ids),'output_tokens':len(output),'cache_hit':False,
                'backend':'cpu-fixture-not-llm','token_source':'actual_tokenizer_cpu_fixture'}
            entry['response']=response
            return response
    def execute(backend):
        try:return predict_longtable(sample,backend,student,protocol),None
        except Exception as exc:return None,{'type':type(exc).__name__,'message':str(exc)}
    backend=Backend();prediction,error=execute(backend)
    class Recorded:
        used=0
        def generate(self,messages):
            if self.used>=len(backend.history):raise RuntimeError('Unexpected CPU replay request')
            entry=backend.history[self.used];self.used+=1
            if messages!=entry['messages']:raise RuntimeError('Actual full-stage message changed')
            if 'context_failure' in entry:raise ContextLimitError(*entry['context_failure'])
            return deepcopy(entry['response'])
    replay_backend=Recorded();fresh,fresh_error=execute(replay_backend)
    if fresh_error!=error or replay_backend.used!=len(backend.history):raise ValueError('Full-stage exception/event replay differs')
    if prediction is not None:
        for field in ('status','failure','answer','view','first_plan','attempts','trace'):
            if prediction[field]!=fresh[field]:raise ValueError('Full-stage replay differs: '+field)
        for key,value in prediction['metrics'].items():
            if not key.endswith('_seconds') and fresh['metrics'][key]!=value:raise ValueError('Full-stage budget replay differs')
    structural=(prediction is not None and prediction['status']=='ok' and
                (prediction['answer']=='CPU_FIXTURE' if protocol.group=='L0' else prediction['answer']==len(sample['table']['rows'])))
    return {'prediction':prediction,'unhandled_exception':error,'history':backend.history,
        'replayed':True,'fixture_output_matches':structural,'question_semantics_checked':False,
        'fixture_only':True,'real_model_calls':0,'training_approved':False}


def audit(root,library,parent,tables):
    os.environ['CUDA_VISIBLE_DEVICES']='';os.environ['HF_HUB_OFFLINE']='1'
    inputs=json.loads((root/'input-sha256.json').read_text())
    for name,value in inputs.items():
        if hashlib.sha256((root/name).read_bytes()).hexdigest()!=value:raise ValueError('Full-stage audit input changed: '+name)
    manifest=json.loads((library/'input-sha256.json').read_text())
    for name,value in manifest.items():
        if hashlib.sha256((library/name).read_bytes()).hexdigest()!=value:raise ValueError('Frozen first-request library changed: '+name)
    sys.path.insert(0,str(library/'source'))
    from tableqa.data import digest
    from tableqa.chapter4 import load_parquet_table,original_path
    from transformers import AutoTokenizer
    import tableqa.longtable
    if not Path(tableqa.longtable.__file__).resolve().is_relative_to((library/'source').resolve()):raise ValueError('Wrong query source')
    source=library/'sources';samples=json.loads((source/'samples.json').read_text());selection=json.loads((source/'report.json').read_text())
    raw=json.loads((parent/'report.json').read_text());terminal=json.loads((parent/'terminal.json').read_text())
    if (len(samples)!=100 or digest(samples)!=selection['samples_hash'] or raw['samples_hash']!=digest(samples) or
            terminal['phase']!='chapter4_source_tables_verified' or terminal['exit_code']!=0 or
            any(raw['selected_eval_overlap'].values())):raise ValueError('Verified common train100 required')
    if hashlib.sha256((library/'result/report.json').read_bytes()).hexdigest()!='5c9b869c38b2c5f0b470a4fcf61881dda08c79d66eacb2bcbcf626db9db2f70b':
        raise ValueError('Original first-request proof changed')
    firsts=json.loads((library/'result/records.json').read_text())
    firsts={(r['variant'],r['sample_index']):r for r in firsts}
    tokenizers={}
    for role,name in [('student','qa-tokenizer'),('teacher','teacher-tokenizer')]:
        cache=library/'source/runs/hitab-extension-20261117'/name
        identity=json.loads((cache/'verification.json').read_text())
        for filename,entry in identity['files'].items():
            if hashlib.sha256((cache/filename).read_bytes()).hexdigest()!=entry['sha256']:raise ValueError('Tokenizer changed')
        tokenizers[role]=AutoTokenizer.from_pretrained(str(cache),local_files_only=True,trust_remote_code=False)
    output=root/'fixture-traces.jsonl'
    if output.exists():raise FileExistsError('Never restart existing full-stage CPU audit')
    groups={};current=None;table=None;completed=0
    with output.open('x') as stream:
        for index,sample in sorted(enumerate(samples),key=lambda pair:(pair[1]['table_id'],pair[0])):
            tid=sample['table_id']
            if current!=tid:
                table=None;gc.collect();path=original_path(tables,tid)
                if hashlib.sha256(path.read_bytes()).hexdigest()!=raw['actual_parquet_files'][tid]['sha256']:raise ValueError('Original Parquet changed')
                table=load_parquet_table(path);current=tid
            full={**sample,'table':table}
            for name,(protocol,replies) in scenarios(len(table['headers'])).items():
                result=run_case(full,tokenizers['student'],tokenizers['teacher'],protocol,replies)
                if name in {'L0','L1','L2','L3','L4','L4_no_probe','L4_generic_feedback','L4_no_repair_training'}:
                    first=firsts[name,index];history=result['history']
                    if not history or history[0]['messages']!=first['messages']:raise ValueError('Original first-request prefix differs')
                    response=history[0]['response']
                    if response and (response['input_token_ids']!=first['teacher_input_token_ids'] or
                                     response['student_input_token_ids']!=first['input_token_ids']):raise ValueError('First actual token prefix differs')
                summary=groups.setdefault(name,{'attempted':0,'returned_ok':0,'fixture_output_matches':0,
                    'unhandled':Counter(),'pipeline_failures':Counter(),'model_calls_fixture':0,'repairs':0,'probes':0})
                summary['attempted']+=1;summary['fixture_output_matches']+=result['fixture_output_matches']
                prediction=result['prediction']
                if prediction:
                    summary['returned_ok']+=prediction['status']=='ok'
                    summary['model_calls_fixture']+=prediction['metrics']['model_calls']
                    summary['repairs']+=prediction['metrics']['repairs'];summary['probes']+=prediction['metrics']['probes']
                    if prediction['failure']:summary['pipeline_failures'][prediction['failure']['code']]+=1
                else:summary['unhandled'][result['unhandled_exception']['type']]+=1
                stream.write(json.dumps({'source_index':index,'id':sample['id'],'variant':name,**result},ensure_ascii=False)+'\n');stream.flush()
                if result['unhandled_exception']:gc.collect()
                completed+=1
                (root/'progress.json').write_text(json.dumps({'completed':completed,'total':1200,'last_source_index':index,'last_variant':name,'time':time.time()}))
    report={'samples_hash':digest(samples),'sources':100,'tables':len({s['table_id'] for s in samples}),
        'fixture_episodes':completed,'groups':groups,'model_and_sql_pipeline_replayed_on_server':True,
        'question_answer_accuracy':None,'natural_probe_or_repair_rate':None,'weight_training':False,
        'real_model_calls':0,'training_records_created':0,'automatic_training_approval':False,
        'complete_table_length_classification_verified':False,'concurrent_with_P0_inference':True,
        'formal_efficiency_measurement':False,'frozen_library_payloads_verified':len(manifest),
        'input_sha256':inputs,
        'trace_sha256':hashlib.sha256(output.read_bytes()).hexdigest()}
    (root/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('root','library','parent','tables'):parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args();root=args.root.resolve()
    if (root/'launch.json').exists():raise FileExistsError('Never restart prior audit')
    (root/'launch.json').write_text(json.dumps({'pid':os.getpid(),
        'start_ticks':Path('/proc/self/stat').read_text().rsplit(')',1)[1].split()[19],'time':time.time()}))
    try:
        report=audit(root,args.library.resolve(),args.parent.resolve(),args.tables.resolve())
        (root/'terminal.json').write_text(json.dumps({'phase':'chapter4_full_stage_fixture_audited','exit_code':0,'time':time.time()}))
        print(json.dumps({'fixture_episodes':report['fixture_episodes'],'groups':report['groups']}),flush=True)
    except BaseException as exc:
        (root/'terminal.json').write_text(json.dumps({'phase':'failed','exit_code':1,'error':repr(exc),'time':time.time()}))
        raise
