"""共同原表100来源/500任务的受控CPU采集验收，绝不生成教师监督。"""
import argparse
import gc
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import time


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def run(root,library,parent,tables):
    read=lambda p:json.loads(p.read_text())
    for name,value in read(root/'input-sha256.json').items():
        if sha(root/name)!=value:raise ValueError('CPU package changed')
    if sha(library/'input-sha256.json')!='c796e7d43e85983e120aa7b2e863dd0bd9083d810827a812752367d87a09ed72':
        raise ValueError('Wrong original library')
    for name,value in read(library/'input-sha256.json').items():
        if sha(library/name)!=value:raise ValueError('Original library changed')
    if sha(parent/'report.json')!='9352e4e8f8cc9778b72d30a062c4ccb53604189c09b745960fbea6610a1c797b':
        raise ValueError('Wrong actual table identity audit')
    sys.path.insert(0,str(library/'source'))
    from tableqa.chapter4 import load_parquet_table,original_path
    from tableqa.data import digest
    from transformers import AutoTokenizer
    spec=importlib.util.spec_from_file_location('tableqa.chapter4_collection',root/'collection.py')
    collection=importlib.util.module_from_spec(spec);sys.modules[spec.name]=collection;spec.loader.exec_module(collection)
    samples=read(library/'sources/samples.json');registration=read(root/'registration.json')
    if digest(samples)!='db8a3ea54e22b35eba89a10b99c914db885c36028a967fd5f00b0ef9c516fbce':
        raise ValueError('Wrong fixed sources')
    registration['fixture_only']=True
    raw=read(parent/'report.json');tokenizers=[]
    for name in ('teacher-tokenizer','qa-tokenizer'):
        cache=library/'source/runs/hitab-extension-20261117'/name
        for filename,entry in read(cache/'verification.json')['files'].items():
            if sha(cache/filename)!=entry['sha256']:raise ValueError('Tokenizer changed')
        tokenizers.append(AutoTokenizer.from_pretrained(str(cache),local_files_only=True,trust_remote_code=False))
    current=None;table=None
    def materialize(sample):
        nonlocal current,table
        if sample['table_id']!=current:
            table=None;gc.collect();path=original_path(tables,sample['table_id'])
            if sha(path)!=raw['actual_parquet_files'][sample['table_id']]['sha256']:raise ValueError('Raw Parquet changed')
            table=load_parquet_table(path);current=sample['table_id']
        return {**sample,'table':table}
    class Fixture:
        def generate(self,messages):
            phase=json.loads(messages[1]['content'])['phase']
            value=({'columns':['c0'],'strategy':'head'} if phase=='view' else
                {'plan':{'filters':[],'by':[],'select':[{'fn':'count'}]}} if phase=='plan' else
                {'result_id':'result','format':'scalar','index':0})
            ids=tokenizers[0].apply_chat_template(messages,tokenize=True,add_generation_prompt=True)
            text=json.dumps(value);out=tokenizers[0].encode(text,add_special_tokens=False)
            return {'text':text,'raw_text':text,'input_token_ids':ids,'output_token_ids':out,
                'input_tokens':len(ids),'output_tokens':len(out),'cache_hit':False,'backend':'cpu-fixture-not-llm'}
    result=collection.collect_batch(samples,registration,materialize,Fixture(),*tokenizers,root/'batch')
    result.update(fixture_only=True,real_model_calls=0,training_approved=False,official_accuracy=None,
        local_parquet_replay_claimed=False,formal_efficiency_measurement=False)
    (root/'report.json').write_text(json.dumps(result,indent=2)+'\n');return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('root','library','parent','tables'):parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args();root=args.root.resolve()
    if (root/'launch.json').exists():raise FileExistsError('Never restart existing CPU batch')
    import resource
    resource.setrlimit(resource.RLIMIT_AS,(96*1024**3,96*1024**3));os.nice(10)
    (root/'launch.json').write_text(json.dumps({'pid':os.getpid(),'start_ticks':Path('/proc/self/stat').read_text().rsplit(')',1)[1].split()[19],'unix':time.time()}))
    try:
        run(root,args.library,args.parent,args.tables)
        (root/'terminal.json').write_text(json.dumps({'phase':'chapter4_collection_batch_fixture_replayed','exit_code':0,'unix':time.time()}))
    except BaseException as exc:
        (root/'terminal.json').write_text(json.dumps({'phase':'failed','exit_code':1,'error':repr(exc),'unix':time.time()}));raise
