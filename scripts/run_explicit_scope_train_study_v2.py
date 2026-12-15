"""独立train100角色可行性：冻结/服务器CPU预检/有限模型调用/完整重放。"""
import argparse
from collections import Counter
import csv
import io
import json
from pathlib import Path
import shutil
import subprocess
import time
import zipfile

from scripts.prepare_role_train_sources import identity as table_identity,select_ids,SEED
from scripts.run_accuracy_study import cfg
from scripts.run_component_train_pilot import sha,load,save,require,TokenAuditedModel
from tableqa.data import digest,example
from tableqa.role_pipeline import predict,replay,METHOD,COMPACT_METHOD
from tableqa.role_scope_schema_v2 import PIPELINE_METHOD as PROGRAM_SCOPE_METHOD,METHOD as SCOPE_DECLARATION_METHOD
from tableqa.role_scope_declarations import COMPILER as SCOPE_COMPILER

METHODS={'explicit_scope_schema_v2':PROGRAM_SCOPE_METHOD}


def declaration_protocol(protocol):
    """旧冻结包无新字段时仍只认原方法，新协议必须显式绑定。"""
    value=protocol.get('declaration_protocol','explicit_scope_schema_v2')
    require(value in METHODS and protocol['method']==METHODS[value],'Method/declaration protocol changed')
    if value=='explicit_scope_schema_v2':
        require(protocol.get('scope_compiler')==SCOPE_COMPILER and
                protocol.get('declaration_method')==SCOPE_DECLARATION_METHOD,'Scope compiler/declaration identity changed')
    return value


def terminal_phase(protocol):
    return {'expanded':'role_train100_replayed','compact_ranges':'compact_role_train100_replayed',
            'explicit_scope_schema_v2':'explicit_scope_v2_role_train100_replayed'}[declaration_protocol(protocol)]


def freeze(workspace,root,*,sources=None,cpu=None,protocol='explicit_scope_schema_v2'):
    require(not root.exists(),'Preserve existing role study')
    require(protocol in METHODS,'Unknown declaration protocol')
    sources=sources or workspace/'runs/p0-role-training-sources-20261201'
    cpu=cpu or workspace/'runs/p0-role-training-preflight-20261201'
    samples=load(sources/'samples.json');selection=load(sources/'report.json');pre=load(cpu/'report.json')
    require(digest(samples)==selection['samples_hash']==pre['samples_hash'] and len(samples)==100,'Source/CPU binding changed')
    method=METHODS[protocol]
    require(pre['method']==method and pre.get('declaration_protocol','expanded')==protocol,'CPU declaration protocol changed')
    if protocol=='explicit_scope_schema_v2':
        require(pre.get('scope_compiler')==SCOPE_COMPILER and pre.get('declaration_method')==SCOPE_DECLARATION_METHOD,
                'CPU scope compiler/declaration identity changed')
        require(pre.get('repair_fixture_records_replayed')==300 and pre.get('repair_actual_message_pairs')==1200 and
                digest(load(cpu/'repair-records.json'))==pre.get('repair_records_hash'),'Actual shared-repair CPU proof required')
    require(all(v==0 for v in selection['qa_training_overlap'].values()),'QA training overlap')
    for path,expected in pre['source_sha256'].items():require(sha(workspace/path)==expected,'CPU source changed: '+path)
    records=load(cpu/'records.json');require(digest(records)==pre['records_hash'],'CPU records changed')
    retained=load(workspace/'configs/retained_method_20261123.json')
    parent=load(workspace/'runs/r2-training-pilot-ready-20261123/proposal.json')
    root.mkdir(parents=True)
    for source,name in [(sources/'samples.json','samples.json'),(sources/'report.json','selection.json'),
        (sources/'blocked-identities.json','blocked-identities.json'),(cpu/'report.json','cpu-preflight.json'),
        (cpu/'records.json','cpu-records.json'),(workspace/'runs/accuracy-repair-goal-20261113/official-training-raw.zip','official-train.zip')]:
        shutil.copyfile(source,root/name)
    if protocol=='explicit_scope_schema_v2':shutil.copyfile(cpu/'repair-records.json',root/'repair-records.json')
    manifest={}
    for directory in ('tableqa','scripts'):
        for path in sorted((workspace/directory).rglob('*.py')):
            name=path.relative_to(workspace).as_posix();target=root/'source'/name
            target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(path,target);manifest[name]=sha(target)
    save(root/'source/source-manifest.json',manifest)
    inputs={name:sha(root/name) for name in ('samples.json','selection.json','blocked-identities.json',
                                          'cpu-preflight.json','cpu-records.json','official-train.zip')}
    if protocol=='explicit_scope_schema_v2':inputs['repair-records.json']=sha(root/'repair-records.json')
    declaration_mode=protocol
    protocol={'method':method,'samples_hash':digest(samples),'source_manifest_hash':digest(manifest),'inputs':inputs,
        'teacher':retained['teacher_model'],'qa':retained['qa_models']['tabfact'],'model_files':parent['model_files'],
        'qa_adapter_hash':retained['qa_adapter_hashes']['tabfact'],'questions':100,'max_attempts':400,
        'one_shared_repair':True,'no_warmup':True,'weight_training':False,'dev_confirmation_test':False,
        'automatic_adoption':False,'training_approval':False,'selection_seed':selection['selection']['seed']}
    if declaration_mode!='expanded':protocol['declaration_protocol']=declaration_mode
    if declaration_mode=='explicit_scope_schema_v2':
        protocol.update(scope_compiler=SCOPE_COMPILER,declaration_method=SCOPE_DECLARATION_METHOD,
                        cpu_repair_records=300,cpu_repair_message_pairs=1200)
    save(root/'protocol.json',{**protocol,'protocol_hash':digest(protocol)})


def bootstrap(root):
    p=load(root/'protocol.json');body=dict(p);expected=body.pop('protocol_hash')
    require(digest(body)==expected,'Protocol changed')
    declaration_protocol(p)
    if p.get('declaration_protocol')=='explicit_scope_schema_v2':
        require(p.get('cpu_repair_records')==300 and p.get('cpu_repair_message_pairs')==1200 and
                'repair-records.json' in p['inputs'],'Explicit scope-repair proof binding required')
    require(p['questions']==100 and p['max_attempts']==400 and p['one_shared_repair'] and
            not p['weight_training'] and not p['dev_confirmation_test'] and not p['automatic_adoption'], 'Scope changed')
    for name,expected in p['inputs'].items():require(sha(root/name)==expected,'Frozen input changed: '+name)
    manifest=load(root/'source/source-manifest.json')
    require(digest(manifest)==p['source_manifest_hash'],'Source manifest changed')
    source=Path(__file__).resolve().parents[1]
    for name,expected in manifest.items():require(sha(source/name)==expected,'Executed source changed: '+name)
    samples=load(root/'samples.json')
    require(digest(samples)==p['samples_hash'] and len(samples)==100 and
            len({s['id'] for s in samples})==100 and all(s['dataset']=='tabfact' and s['split']=='train' for s in samples),
            'Exactly frozen official train100 required')
    for role in ('teacher','qa'):
        require(p[role]['backend']=='local' and p[role]['max_input_tokens']==3584 and
                p[role]['max_new_tokens']==512 and p[role]['seed']==42,'Original model budget required')
    return p,samples


def preflight(root):
    from transformers import AutoTokenizer
    p,samples=bootstrap(root);selection=load(root/'selection.json');blocked=load(root/'blocked-identities.json')
    require(sha(root/'official-train.zip')==selection['official_archive_sha256'],'Official raw archive changed')
    bundle=zipfile.ZipFile(root/'official-train.zip');raw=bundle.read('tabfact/tokenized_data/train_examples.json')
    require(__import__('hashlib').sha256(raw).hexdigest()==selection['official_train_json_sha256'],'Official train JSON changed')
    official=json.loads(raw);identities={};tables={}
    for tid in official:
        matrix=list(csv.reader(io.StringIO(bundle.read('tabfact/data/all_csv/'+tid).decode('utf-8'),newline=''),delimiter='#'))
        table={'headers':matrix[0],'rows':matrix[1:]};identities[tid]=table_identity(tid,table)
        if tid in selection['selected_table_sha256']:tables[tid]=table
    ids,actual=select_ids({tid:len(v[0]) for tid,v in official.items()},identities,blocked,count=100,seed=p['selection_seed'])
    require(ids==[s['id'] for s in samples] and actual==selection['selection'],'Fixed hash selection changed')
    for sample in samples:
        tid,index=sample['id'].rsplit(':',1);index=int(index);questions,labels,caption=official[tid]
        table=tables[tid]
        rebuilt=example('tabfact','train',sample['id'],tid,table['headers'],table['rows'],questions[index],int(labels[index]),title=caption)
        require(digest(rebuilt)==digest(sample),'Official normalized source changed')
        require(__import__('hashlib').sha256(bundle.read('tabfact/data/all_csv/'+tid)).hexdigest()==selection['selected_table_sha256'][tid],
                'Official selected CSV changed')
    for role in ('teacher','qa'):
        for name,expected in p['model_files'][role].items():require(sha(Path(p[role]['model'])/name)==expected,'Original model changed: '+role+'/'+name)
    adapter=Path(p['qa']['adapter'])
    require(digest({n:sha(adapter/n) for n in ('adapter_config.json','adapter_model.safetensors')})==p['qa_adapter_hash'],'QA adapter changed')
    tokenizers={role:AutoTokenizer.from_pretrained(p[role]['model'],local_files_only=True,trust_remote_code=False) for role in ('teacher','qa')}
    records=load(root/'cpu-records.json');require(digest(records)==load(root/'cpu-preflight.json')['records_hash'],'CPU fixture changed')
    entries=0
    for sample,record in zip(samples,records):
        replay(sample,record,cfg(),declaration_protocol=declaration_protocol(p))
        for entry in record['generation_trace']:
            tok=tokenizers['qa' if entry['phase']=='qa' else 'teacher'];response=entry['response']
            require(tok.apply_chat_template(entry['messages'],tokenize=True,add_generation_prompt=True)==response['input_token_ids'],
                    'Actual server entry input IDs changed')
            require(tok.decode(response['output_token_ids'],skip_special_tokens=True)==response['raw_text'],'CPU fixture output decode changed')
            entries+=1
    result={'protocol_hash':p['protocol_hash'],'official_sources_rebuilt':100,'fixed_hash_selection_reproduced':True,
            'model_and_adapter_files_verified':True,'actual_entry_message_token_pairs_verified':entries,
            'new_model_calls':0,'fixture_is_semantically_verified':False,'real_plan_qa_repair_budget_known':False}
    if declaration_protocol(p)=='explicit_scope_schema_v2':
        repairs=load(root/'repair-records.json');cpu=load(root/'cpu-preflight.json')
        require(len(repairs)==300 and digest(repairs)==cpu['repair_records_hash'],'Repair fixture changed')
        repair_entries=0;seen=set()
        for item in repairs:
            index=item['sample_index'];case=item['case'];key=(index,case)
            require(key not in seen and 0<=index<100 and case in {'declaration_schema','plan_column','qa_schema'},
                    'Exact independent repair coverage required')
            seen.add(key);record=item['record'];replay(samples[index],record,cfg(),declaration_protocol='explicit_scope_schema_v2')
            require(record['metrics']['model_calls']==4 and record['metrics']['repairs']==1,'Shared repair CPU cap differs')
            for entry in record['generation_trace']:
                tok=tokenizers['qa' if entry['phase']=='qa' else 'teacher'];response=entry['response']
                require(tok.apply_chat_template(entry['messages'],tokenize=True,add_generation_prompt=True)==response['input_token_ids'],
                        'Server actual repair input IDs differ')
                require(tok.decode(response['output_token_ids'],skip_special_tokens=True)==response['raw_text'],
                        'Server actual repair output decode differs')
                repair_entries+=1
        require(repair_entries==1200,'Full actual repair message coverage required')
        result.update(actual_repair_records_replayed=300,actual_repair_message_token_pairs_verified=repair_entries)
    save(root/'server-preflight.json',result);return result


def run(root):
    p,samples=bootstrap(root);pre=load(root/'server-preflight.json')
    require(pre['protocol_hash']==p['protocol_hash'] and pre['model_and_adapter_files_verified'] and
            pre['official_sources_rebuilt']==100 and pre['actual_entry_message_token_pairs_verified']==300,'Preflight incomplete')
    if declaration_protocol(p)=='explicit_scope_schema_v2':
        require(pre.get('actual_repair_records_replayed')==300 and
                pre.get('actual_repair_message_token_pairs_verified')==1200,'Scope repair preflight incomplete')
    require(not (root/'results').exists(),'Never restart an existing role study')
    require(not subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'],text=True).strip(),'GPU occupied')
    (root/'results').mkdir();save(root/'queue-status.json',{'phase':'loading_models','completed':0,'time':time.time()})
    from tableqa.models import make_model
    teacher=TokenAuditedModel(make_model(p['teacher']));qa=TokenAuditedModel(make_model(p['qa']))
    for i,sample in enumerate(samples):
        record=predict(sample,teacher,qa,cfg(),declaration_protocol=declaration_protocol(p))
        require(record['metrics']['model_calls']<=4 and record['metrics']['repairs']<=1,'Shared budget exceeded')
        save(root/'results'/f'{i:03d}.json',record)
        save(root/'queue-status.json',{'phase':'role_train','completed':i+1,'time':time.time()})


def verify(root,teacher_tokenizer=None,qa_tokenizer=None):
    from transformers import AutoTokenizer
    from tableqa.models import first_object_end
    p,samples=bootstrap(root)
    paths={'teacher':teacher_tokenizer or Path(p['teacher']['model']),'qa':qa_tokenizer or Path(p['qa']['model'])}
    for role,path in paths.items():
        for name in ('tokenizer.json','tokenizer_config.json','merges.txt','vocab.json'):
            require(sha(path/name)==p['model_files'][role][name],'Verification tokenizer changed')
    toks={r:AutoTokenizer.from_pretrained(str(path),local_files_only=True,trust_remote_code=False) for r,path in paths.items()}
    require(len(list((root/'results').glob('*.json')))==100,'Full attempted denominator required')
    counts=Counter();attempts=0;returned=0;matched=0;backends=Counter()
    for i,sample in enumerate(samples):
        record=load(root/'results'/f'{i:03d}.json');replay(sample,record,cfg(),declaration_protocol=declaration_protocol(p))
        counts[record['status']]+=1;attempts+=record['metrics']['model_calls']
        matched+=record['status']=='ok' and record['answer']==sample['reference']
        for entry in record['generation_trace']:
            tok=toks['qa' if entry['phase']=='qa' else 'teacher']
            ids=tok.apply_chat_template(entry['messages'],tokenize=True,add_generation_prompt=True);response=entry['response']
            if response is None:
                backends[entry['backend_failure']['type']]+=1
                if entry['backend_failure']['type']=='ContextLimitError':
                    require(entry['backend_failure']['input_tokens']==len(ids) and len(ids)>3584,'Recorded context failure differs')
                continue
            returned+=1;require(response['backend']=='local','Synthetic response cannot be a real result')
            require(ids==response['input_token_ids'] and len(ids)<=3584 and len(ids)==response['input_tokens'],'Actual input tensor differs')
            output=response['output_token_ids'];raw=tok.decode(output,skip_special_tokens=True);end=first_object_end(raw)
            require(raw==response['raw_text'] and response['text']==(raw[:end] if end is not None else raw),'Actual decode differs')
            require(len(output)==response['output_tokens'] and len(output)<=512,'Actual output budget differs')
        require(record['metrics']['model_calls']<=4 and record['metrics']['repairs']<=1,'Per-question budget exceeded')
    require(attempts<=400,'Total budget exceeded')
    result={'questions':100,'records_replayed':100,'attempts':attempts,'returned':returned,'status_counts':dict(counts),
            'backend_failures':dict(backends),'weak_answer_matches':matched,'actual_tokens_messages_execution_verified':True,
            'semantic_human_review_complete':False,'training_approved':False,'accuracy_improvement_proven':False}
    save(root/'independent-replay.json',result)
    terminal=terminal_phase(p)
    save(root/'terminal-status.json',{'phase':terminal,'exit_code':0,'time':time.time()});return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=['freeze','preflight','run','verify']);parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--teacher-tokenizer',type=Path);parser.add_argument('--qa-tokenizer',type=Path)
    parser.add_argument('--sources',type=Path);parser.add_argument('--cpu',type=Path)
    parser.add_argument('--declaration-protocol',choices=tuple(METHODS),default='explicit_scope_schema_v2')
    args=parser.parse_args();root=args.root.resolve()
    if args.mode=='freeze':freeze(Path(__file__).resolve().parents[1],root,sources=args.sources,cpu=args.cpu,
                                 protocol=args.declaration_protocol)
    elif args.mode=='preflight':print(preflight(root))
    elif args.mode=='run':run(root)
    else:print(verify(root,args.teacher_tokenizer,args.qa_tokenizer))
