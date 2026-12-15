"""先固定未研究的HiTab训练来源，再做三组CPU入口/token预算预检。

所有响应均研究者替身，不是模型选列、正确率或可答性验证。官方源
文件逐SHA认证；排除既有512/4096训练研究整表及官方dev整表后取题，
不按长度/参考/题面挑题。失败及超限不换题。
"""
import argparse
import hashlib
import json
from pathlib import Path

from tableqa.data import digest,read_jsonl,write_jsonl
from tableqa.fresh_training_sources import select_sources
from tableqa.hitab import HiTabSource,fingerprints
from tableqa.hitab_pipeline import prepare as original_prepare,answer as original_answer,identity as original_identity
from tableqa.hitab_schema_first import prepare,answer,identity,schema_catalog
from tableqa.models import ReplayModel
from scripts.run_accuracy_study import cfg


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def build(output,count=100):
    from transformers import AutoTokenizer
    repo=Path(__file__).resolve().parents[1]
    if output.exists():raise ValueError('Preserve prior study')
    raw=repo/'runs/hitab-extension-20261117/raw'
    authentication=json.loads((repo/'runs/hitab-qa-scale-4096-ready-20261123/protocol.json').read_text(encoding='utf-8'))
    raw_hashes={}
    for name in ('train_samples.jsonl','dev_samples.jsonl','tables.zip'):
        path=raw/'data'/name;actual=sha(path)
        if actual!=authentication['files']['raw/data/'+name]:raise ValueError('Official raw file changed: '+name)
        raw_hashes[name]=actual
    blocked=[];bindings={}
    for rel in ('runs/hitab-official-qa-candidate-20261118/sources.jsonl',
                'runs/hitab-qa-scale-4096-ready-20261123/sources.jsonl',
                'runs/hitab-extension-20261117/development/samples.jsonl',
                'runs/hitab-extension-20261117/confirmation/samples.jsonl'):
        path=repo/rel;rows=read_jsonl(path)
        if any(s['dataset']!='hitab' for s in rows):raise ValueError('Invalid blocked dataset')
        blocked.extend(rows);bindings[rel]=sha(path)
        if 'official-qa-candidate' in rel:
            expected=json.loads((path.parent/'training-protocol.json').read_text(encoding='utf-8'))['sources_hash']
            if digest(rows)!=expected:raise ValueError('Original512 source pool changed')
        if '4096-ready' in rel and sha(path)!=authentication['files']['sources.jsonl']:
            raise ValueError('Original4096 source pool changed')
    # 不读取/评分新的dev问题，只取已认证公开划分的table_id作整表隔离。
    dev_table_ids={str(r['table_id']) for r in read_jsonl(raw/'data/dev_samples.jsonl')}
    blocked_raw={k:{s['_source_fingerprints'][k] for s in blocked} for k in ('structure','cell_bag')}
    dev_source=HiTabSource(raw,'validation')
    for tid in sorted(dev_table_ids):
        fp=fingerprints(dev_source.raw_table(tid))
        for key in blocked_raw:blocked_raw[key].add(fp[key])
    source=HiTabSource(raw,'train');pool=[]
    # 每个官方train原表只编码一次，其余问题的公开结构仍由sample完整认证。
    for uid,record in source.records.items():
        if str(record['table_id']) in dev_table_ids:continue
        s=source.sample(uid)
        if any(s['_source_fingerprints'][k] in blocked_raw[k] for k in blocked_raw):continue
        pool.append(s)
    samples,selection=select_sources(pool,blocked,count=count,seed='hitab-schema-three-arm-new-train-20261130',dataset='hitab')
    folder=repo/'runs/hitab-extension-20261117/teacher-tokenizer'
    parent=json.loads((repo/'runs/r2-training-pilot-ready-20261123/proposal.json').read_text(encoding='utf-8'))
    token_hashes={n:sha(folder/n) for n in ('tokenizer.json','tokenizer_config.json','vocab.json','merges.txt')}
    if any(parent['model_files']['teacher'][n]!=h for n,h in token_hashes.items()):raise ValueError('Teacher tokenizer differs')
    qa_folder=repo/'runs/hitab-extension-20261117/qa-tokenizer'
    qa_hashes={n:sha(qa_folder/n) for n in token_hashes}
    if any(parent['model_files']['qa'][n]!=h for n,h in qa_hashes.items()):raise ValueError('QA tokenizer differs')
    tok=AutoTokenizer.from_pretrained(folder,local_files_only=True)
    qa_tok=AutoTokenizer.from_pretrained(qa_folder,local_files_only=True);cases=[]
    configuration=cfg()
    for sample in samples:
        columns=[c['id'] for c in schema_catalog(sample)['columns']]
        projection={'operations':[{'op':'Delete_unrelated_column','keep_columns':columns}]}
        finish={'operations':[{'op':'Generate_key_rows_abstract'}]}
        row={'id':sample['id'],'table_id':sample['table_id'],'arms':{}};qa_messages=[]
        for arm in ('original','all_columns','selected'):
            model=ReplayModel([finish] if arm=='original' else [projection,finish])
            p=original_prepare(sample,model,configuration) if arm=='original' else prepare(sample,model,configuration,arm)
            qmodel=ReplayModel([{'answer':['CPU_FIXTURE_ONLY']}])
            q=original_answer(sample,p,qmodel,configuration) if arm=='original' else answer(sample,p,qmodel,configuration,arm)
            if p['status']!='prepared' or q['status']!='ok':raise ValueError('CPU three-arm closure failed')
            qa_messages.append(q['initial_messages'])
            entries=[(e,tok,'teacher') for e in p['generation_trace']]+[(e,qa_tok,'qa') for e in q['generation_trace']]
            row['arms'][arm]=[{'phase':e['phase'],'messages_hash':digest(e['messages']),
                'model_role':role,'input_ids_hash':digest(ids),'tokens':len(ids)} for e,tokenizer,role in entries
                for ids in [tokenizer.apply_chat_template(e['messages'],tokenize=True,add_generation_prompt=True)]]
        if any(m!=qa_messages[0] for m in qa_messages):raise ValueError('Whole-table QA fixtures differ')
        cases.append(row)
    summary={arm:{'max_tokens':max(e['tokens'] for c in cases for e in c['arms'][arm]),
        'questions_any_over3584':sum(any(e['tokens']>3584 for e in c['arms'][arm]) for c in cases),
        'phases':{phase:{'max_tokens':max(e['tokens'] for c in cases for e in c['arms'][arm] if e['phase']==phase),
            'over3584':sum(e['tokens']>3584 for c in cases for e in c['arms'][arm] if e['phase']==phase)}
            for phase in sorted({e['phase'] for c in cases for e in c['arms'][arm]})}}
        for arm in ('original','all_columns','selected')}
    report={'scope':'CPU fixtures only; not model column choice or accuracy','selection':selection,
        'raw_file_sha256':raw_hashes,'blocked_input_sha256':bindings,'samples_hash':digest(samples),
        'teacher_tokenizer_sha256':token_hashes,'qa_tokenizer_sha256':qa_hashes,
        'all_official_dev_table_fingerprints_excluded':True,
        'distribution_warning':'Excluding prior length-filtered4096 research tables can enrich long/overbudget cases; not ordinary dev performance',
        'methods':{'original':original_identity(configuration),
        'all_columns':identity(configuration,'all_columns'),'selected':identity(configuration)},
        'fixture_budget':summary,'fixture_selected_keeps_all_columns':True,
        'same_whole_table_fixture_qa':True,'max_real_attempts':{'original':3*count,'all_columns':4*count,'selected':4*count},
        'new_model_generations':0,'weight_training':False,'runtime_freeze_and_server_preflight_pending':True,
        'future_model_selected_columns_and_repair_qa_lengths_unknown':True}
    output.mkdir(parents=True);write_jsonl(output/'samples.jsonl',samples);write_jsonl(output/'cases.jsonl',cases)
    (output/'preflight.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'selection':selection,'budget':summary,'samples_hash':digest(samples)},ensure_ascii=False))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--count',type=int,default=100);a=parser.parse_args();build(a.output,a.count)
