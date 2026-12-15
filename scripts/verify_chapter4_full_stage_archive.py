"""验收完整阶段CPU归档；本地核对消息/token，不冒充本地原表SQL重放。

只有服务器原任务终态后才能使用。受控count(*)不是官方问答答案，
此入口不调用评分器、不创建监督，也不会加载模型权重。
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path


NORMAL = ('L0','L1','L2','L3','L4','L4_no_probe','L4_generic_feedback','L4_no_repair_training')
VARIANTS = NORMAL + ('L4_probe_repair','L4_generic_repair',
    'L4_no_repair_training_probe_repair','L4_no_probe_forced_repair')


def validate_records(records, samples, firsts, student, teacher):
    """全覆盖、身份、两分词器和聚合账本均从逐例原件重算。"""
    expected={(i,v) for i in range(len(samples)) for v in VARIANTS}
    seen=set();groups={};calls=0
    for record in records:
        key=(record['source_index'],record['variant'])
        if key not in expected or key in seen:
            raise ValueError('Duplicate or unexpected source/variant')
        seen.add(key);sample=samples[key[0]]
        if (record['id']!=sample['id'] or not record['fixture_only'] or
                record['real_model_calls']!=0 or record['training_approved'] or
                record['question_semantics_checked'] or not record['replayed']):
            raise ValueError('CPU fixture identity/meaning changed')
        history=record['history']
        if not history:raise ValueError('Missing first request')
        for entry in history:
            ids=list(teacher.apply_chat_template(entry['messages'],tokenize=True,add_generation_prompt=True))
            response=entry['response'];calls+=1
            if response is None:
                if len(ids)<=3584 or entry.get('context_failure')!=[len(ids),3584]:
                    raise ValueError('Missing or false context failure')
                continue
            student_ids=list(student.apply_chat_template(entry['messages'],tokenize=True,add_generation_prompt=True))
            output=list(teacher.encode(response['text'],add_special_tokens=False))
            if (len(ids)>3584 or response['input_token_ids']!=ids or
                    response['student_input_token_ids']!=student_ids or response['output_token_ids']!=output or
                    response['input_tokens']!=len(ids) or response['output_tokens']!=len(output) or
                    response['raw_text']!=response['text'] or response['backend']!='cpu-fixture-not-llm'):
                raise ValueError('Actual CPU tokenizer record differs')
        if key[1] in NORMAL:
            first=firsts[key[1],key[0]];entry=history[0];response=entry['response']
            if entry['messages']!=first['messages'] or response is None or (
                    response['input_token_ids']!=first['teacher_input_token_ids'] or
                    response['student_input_token_ids']!=first['input_token_ids']):
                raise ValueError('Original first request differs')
        summary=groups.setdefault(key[1],{'attempted':0,'returned_ok':0,'fixture_output_matches':0,
            'unhandled':Counter(),'pipeline_failures':Counter(),'model_calls_fixture':0,'repairs':0,'probes':0})
        summary['attempted']+=1;summary['fixture_output_matches']+=record['fixture_output_matches']
        prediction=record['prediction'];error=record['unhandled_exception']
        if prediction is None:
            if error is None or record['fixture_output_matches']:raise ValueError('Missing executor failure')
            summary['unhandled'][error['type']]+=1
        else:
            if error is not None:raise ValueError('Contradictory executor states')
            summary['returned_ok']+=prediction['status']=='ok'
            for field,metric in [('model_calls_fixture','model_calls'),('repairs','repairs'),('probes','probes')]:
                summary[field]+=prediction['metrics'][metric]
            if prediction['failure']:summary['pipeline_failures'][prediction['failure']['code']]+=1
    if seen!=expected:raise ValueError('Missing fixture episodes')
    return groups,calls


def verify(root, metadata, ready, samples_path, first_path, tokenizer_root):
    """以下载清单绑定原件；不修改归档目录，不声称重读Parquet。"""
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    read=lambda p:json.loads(p.read_text(encoding='utf-8'))
    manifest=read(root/'output-sha256.json');meta=read(metadata)
    if set(manifest['files'])!={'report.json','fixture-traces.jsonl','launch.json','terminal.json','input-sha256.json'}:
        raise ValueError('Incomplete output manifest')
    if sha(root/'output-sha256.json')!=meta['output_manifest_sha256']:
        raise ValueError('Output manifest changed')
    for name,value in manifest['files'].items():
        path=(root/name).resolve()
        if not path.is_relative_to(root.resolve()) or sha(path)!=value:raise ValueError('Output changed: '+name)
    inputs=read(root/'input-sha256.json')
    if inputs!=read(ready/'input-sha256.json'):raise ValueError('Frozen audit package differs')
    for name,value in inputs.items():
        if sha(ready/name)!=value:raise ValueError('Local audit source changed')
    terminal=read(root/'terminal.json');launch=read(root/'launch.json');report=read(root/'report.json')
    if (terminal['phase']!='chapter4_full_stage_fixture_audited' or terminal['exit_code']!=0 or
            launch['pid']!=4020025 or launch['start_ticks']!='1193488901'):
        raise ValueError('Wrong original task terminal')
    samples=read(samples_path)
    # 使用父库同样的digest定义；其输出先与已经登记的样本hash交叉核对。
    from tableqa.data import digest
    if len(samples)!=100 or digest(samples)!='db8a3ea54e22b35eba89a10b99c914db885c36028a967fd5f00b0ef9c516fbce':
        raise ValueError('Wrong fixed common sources')
    if (report['samples_hash']!=digest(samples) or report['fixture_episodes']!=1200 or
            report['real_model_calls'] or report['training_records_created'] or
            report['question_answer_accuracy'] is not None or report['formal_efficiency_measurement'] or
            report['complete_table_length_classification_verified'] or report['input_sha256']!=inputs or
            report['trace_sha256']!=sha(root/'fixture-traces.jsonl')):
        raise ValueError('Invalid fixture report interpretation')
    from transformers import AutoTokenizer
    tokenizers=[]
    for name in ('qa-tokenizer','teacher-tokenizer'):
        cache=tokenizer_root/name
        for filename,entry in read(cache/'verification.json')['files'].items():
            if sha(cache/filename)!=entry['sha256']:raise ValueError('Tokenizer cache changed')
        tokenizers.append(AutoTokenizer.from_pretrained(str(cache),local_files_only=True,trust_remote_code=False))
    if sha(first_path)!='e485822b51de68afb02e7c9df60bd6560d73d326164dbf2cc9672733f2a2233a':
        raise ValueError('Original first-request evidence changed')
    firsts={(r['variant'],r['sample_index']):r for r in read(first_path)}
    with (root/'fixture-traces.jsonl').open(encoding='utf-8') as stream:
        groups,calls=validate_records((json.loads(line) for line in stream),samples,firsts,*tokenizers)
    if groups!=report['groups']:raise ValueError('Aggregates differ from complete records')
    for name,value in manifest['files'].items():
        if sha(root/name)!=value:raise ValueError('Original changed during verification')
    return {'fixture_episodes_checked':1200,'tokenizer_requests_checked':calls,
        'first_request_pairs_checked':800,'groups':groups,'real_model_calls':0,
        'local_parquet_or_sql_replay':False,'question_answer_accuracy':None,
        'training_approved':False,'original_outputs_preserved':True}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('root','metadata','ready','samples','firsts','tokenizers','output'):
        parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args()
    if args.output.exists():raise FileExistsError(args.output)
    result=verify(args.root,args.metadata,args.ready,args.samples,args.firsts,args.tokenizers)
    args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k!='groups'}))
