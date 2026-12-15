"""复核完整长度归档的身份、覆盖和统计；不声称本地重新分词整表。"""
import argparse
from collections import Counter,defaultdict
import hashlib
import json
from pathlib import Path

from tableqa.data import digest


def summarize(samples,records):
    """每题恰好一次；未知不能被算成长表或从总分母消失。"""
    seen=set();counts=Counter();tables=defaultdict(Counter);known=[]
    for row in records:
        index=row['source_index']
        if type(index) is not int or index not in range(len(samples)) or index in seen:
            raise ValueError('Duplicate/unexpected length source')
        seen.add(index);sample=samples[index]
        if row['id']!=sample['id'] or row['table_id']!=sample['table_id']:
            raise ValueError('Wrong source identity')
        n=row['complete_input_tokens'];group=row['length_group'];proof=row['proof']
        if n is None:
            if group!='unknown' or not row['error'] or proof is not None:
                raise ValueError('Resource failure must remain unknown')
        else:
            if (type(n) is not int or n<1 or group!=('short' if n<=3584 else 'long') or
                    row['error'] is not None or row['actual_template_calls']!=1 or
                    not isinstance(proof,dict) or proof['input_tokens']!=n or
                    [m['role'] for m in proof['messages']]!=['system','user']):
                raise ValueError('Invalid exact complete input record')
            for value in [proof['input_ids_uint32_le_sha256'],*(m['content_sha256'] for m in proof['messages'])]:
                if len(value)!=64 or any(c not in '0123456789abcdef' for c in value):
                    raise ValueError('Invalid actual template/ID digest')
            known.append(n)
        counts[group]+=1;tables[row['table_id']][group]+=1
    if seen!=set(range(len(samples))):raise ValueError('Missing source in length denominator')
    return {'sources':len(samples),'tables':len(tables),'counts':{g:counts[g] for g in ('short','long','unknown')},
        'minimum_known_tokens':min(known) if known else None,'maximum_known_tokens':max(known) if known else None,
        'per_table':{k:dict(v) for k,v in sorted(tables.items())},'all_lengths_known':counts['unknown']==0,
        'local_full_table_tokenization':False,'question_answer_accuracy':None,'training_approved':False}


def report(root,metadata,ready,samples_path):
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    read=lambda p:json.loads(p.read_text(encoding='utf-8'))
    manifest=read(root/'output-sha256.json');meta=read(metadata)
    if sha(root/'output-sha256.json')!=meta['output_manifest_sha256']:raise ValueError('Output manifest changed')
    if set(manifest['files'])!={'report.json','lengths.jsonl','launch.json','terminal.json','input-sha256.json'}:
        raise ValueError('Incomplete output manifest')
    for name,value in manifest['files'].items():
        if sha(root/name)!=value:raise ValueError('Downloaded output changed')
    inputs=read(root/'input-sha256.json')
    if inputs!=read(ready/'input-sha256.json'):raise ValueError('Frozen audit version changed')
    for name,value in inputs.items():
        if sha(ready/name)!=value:raise ValueError('Frozen input changed')
    launch=read(root/'launch.json');terminal=read(root/'terminal.json');raw=read(root/'report.json')
    if launch['pid']!=4123325 or launch['start_ticks']!='1195351480' or launch.get('address_space_limit_bytes')!=96*1024**3 or terminal['exit_code']!=0:
        raise ValueError('Wrong original length task')
    samples=read(samples_path)
    if len(samples)!=100 or digest(samples)!='db8a3ea54e22b35eba89a10b99c914db885c36028a967fd5f00b0ef9c516fbce':
        raise ValueError('Wrong common frozen100')
    with (root/'lengths.jsonl').open(encoding='utf-8') as stream:
        result=summarize(samples,(json.loads(line) for line in stream))
    expected='chapter4_complete_lengths_measured' if result['all_lengths_known'] else 'chapter4_complete_lengths_partial'
    if (terminal['phase']!=expected or raw['counts']!=result['counts'] or raw['samples_hash']!=digest(samples) or
            raw['sources']!=100 or raw['tables']!=result['tables'] or raw['real_model_calls'] or
            raw['input_budget']!=3584 or raw['generation_reservation']!=512 or raw['total_budget']!=4096 or
            raw['truncated'] or raw['training_approved'] or raw['official_answers_scored'] or
            raw['trace_sha256']!=sha(root/'lengths.jsonl') or
            raw['all_complete_lengths_measured']!=result['all_lengths_known']):
        raise ValueError('Complete budget report disagrees with records')
    result.update(trace_sha256=raw['trace_sha256'],server_actual_full_table_tokenization=True,
        real_model_calls=0,local_record_integrity_and_arithmetic_checked=True)
    for name,value in manifest['files'].items():
        if sha(root/name)!=value:raise ValueError('Original changed during verification')
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('root','metadata','ready','samples','output'):parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args()
    if args.output.exists():raise FileExistsError(args.output)
    result=report(args.root,args.metadata,args.ready,args.samples)
    args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k!='per_table'}))
