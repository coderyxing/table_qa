"""本地验收CPU批量归档身份/token/账本；不声称重新读取原表或执行SQL。"""
import argparse
from collections import Counter
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import zipfile


def verify(root,metadata,ready,library,output):
    read=lambda p:json.loads(p.read_text(encoding='utf-8'))
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    if output.exists():raise FileExistsError(output)
    manifest=read(root/'archive-manifest.json')['files'];meta=read(metadata)
    archive=metadata.parent/'final.zip'
    if sha(archive)!=meta['sha256']:raise ValueError('Downloaded archive SHA differs')
    with zipfile.ZipFile(archive) as bundle:
        if bundle.read('archive-manifest.json')!=(root/'archive-manifest.json').read_bytes():
            raise ValueError('Extracted manifest differs from verified archive')
    for name,value in manifest.items():
        path=(root/name).resolve()
        if not path.is_relative_to(root.resolve()) or sha(path)!=value:raise ValueError('Archive output changed')
    inputs=read(root/'input-sha256.json')
    if inputs!=read(ready/'input-sha256.json'):raise ValueError('Wrong frozen CPU version')
    for name,value in inputs.items():
        if sha(ready/name)!=value:raise ValueError('Frozen input changed')
    launch=read(root/'launch.json');terminal=read(root/'terminal.json');report=read(root/'report.json')
    if (launch['pid']!=110392 or launch['start_ticks']!='1198809832' or terminal['exit_code']!=0 or
            terminal['phase']!='chapter4_collection_batch_fixture_replayed' or
            report['completed']!=500 or not report['fixture_only'] or report['real_model_calls']):
        raise ValueError('Wrong original full CPU terminal')
    if sha(library/'input-sha256.json')!='c796e7d43e85983e120aa7b2e863dd0bd9083d810827a812752367d87a09ed72':
        raise ValueError('Wrong original library manifest')
    for name,value in read(library/'input-sha256.json').items():
        if sha(library/name)!=value:raise ValueError('Frozen library changed')
    sys.path.insert(0,str(library/'source'))
    from tableqa.data import digest
    from transformers import AutoTokenizer
    spec=importlib.util.spec_from_file_location('tableqa.chapter4_collection',root/'collection.py')
    collection=importlib.util.module_from_spec(spec);sys.modules[spec.name]=collection;spec.loader.exec_module(collection)
    tokenizers=[]
    for name in ('teacher-tokenizer','qa-tokenizer'):
        cache=library/'source/runs/hitab-extension-20261117'/name
        for filename,entry in read(cache/'verification.json')['files'].items():
            if sha(cache/filename)!=entry['sha256']:raise ValueError('Tokenizer changed')
        tokenizers.append(AutoTokenizer.from_pretrained(str(cache),local_files_only=True,trust_remote_code=False))
    samples=read(library/'sources/samples.json');registration=read(root/'registration.json')
    if digest(samples)!=registration['samples_hash'] or len(samples)!=100:raise ValueError('Wrong common100')
    names=set();groups=Counter();statuses=Counter();attempts=returned=0
    for item in registration['episodes']:
        name=f"{item['source_index']:03d}-{item['group']}_{item['ablation']}.json"
        if name in names:raise ValueError('Duplicate episode')
        names.add(name);row=read(root/'batch'/name);record=row['record'];sample=samples[item['source_index']]
        if (row['episode']!=item or row['source_index']!=item['source_index'] or not row['fixture_only'] or
                record['training_approved'] or record['binding']['id']!=sample['id'] or
                record['binding']['protocol']!={'group':item['group'],'ablation':item['ablation']}):
            raise ValueError('Episode source/protocol/fixture differs')
        proof=collection.verify_tokens(record,*tokenizers)
        if proof!=row['token_proof'] or row['replay_proof']['events_replayed']!=len(record['backend_events']):
            raise ValueError('Token or event ledger differs')
        n=len(record['backend_events'])
        if n>item['max_calls']:raise ValueError('Call cap exceeded')
        attempts+=n;returned+=proof['returned_responses_verified'];groups[item['group']+'_'+item['ablation']]+=1
        prediction=record['prediction'];statuses[prediction['status'] if prediction else 'unhandled_exception']+=1
    if (len(names)!=500 or {p.name for p in (root/'batch').glob('[0-9]*.json')}!=names or
            dict(groups)!=report['groups'] or attempts!=report['attempts'] or attempts>2100):
        raise ValueError('Full500 coverage or cumulative ledger differs')
    for name,value in manifest.items():
        if sha(root/name)!=value:raise ValueError('Original changed during local verification')
    result={'archive_sha256':meta['sha256'],'original_payloads_preserved':len(manifest),
        'fixture_episodes_checked':500,'actual_token_responses_checked':returned,'attempts':attempts,
        'fixture_status_counts':dict(statuses),'local_parquet_or_sql_replay':False,
        'official_question_semantics_checked':False,'real_model_calls':0,'training_approved':False}
    output.write_text(json.dumps(result,indent=2)+'\n');return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('root','metadata','ready','library','output'):parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args();print(json.dumps(verify(args.root,args.metadata,args.ready,args.library,args.output)))
