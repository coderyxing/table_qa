"""官方标题候选的新训练来源CPU对照准备；不运行GPU或重用旧题调参。"""
import argparse
import json
from pathlib import Path

from tableqa.accuracy_repair import prepare as base_prepare, answer as base_answer
from tableqa.data import digest, read_jsonl, write_jsonl
from tableqa.fresh_training_sources import select_sources, table_identity
from tableqa.models import ReplayModel
from tableqa.wikitq_context import (load_title, metadata_path, method_spec,
    prepare as title_prepare, answer as title_answer)
from scripts.run_accuracy_study import cfg
from scripts.run_fixed_context_qa import sha


def verify_title_only_messages(baseline, candidate, title, title_key='title'):
    """两组实际消息只允许title值变化，防止不知不觉改变提示或证据。"""
    if (len(baseline)!=2 or len(candidate)!=2 or baseline[0]!=candidate[0]
            or baseline[1]['role']!=candidate[1]['role']):
        raise ValueError('Paired system instructions or roles differ')
    a=json.loads(baseline[1]['content']);b=json.loads(candidate[1]['content'])
    if title_key not in ('title','table_title'):raise ValueError('Unknown public title field')
    if a.pop(title_key,None)!='' or b.pop(title_key,None)!=title or a!=b:
        raise ValueError('Paired public payload differs beyond the official page title')


def prepare(output, tokenizer_path):
    """先按来源身份取题，再查长度；测试替身只验证实际消息路径。"""
    from transformers import AutoTokenizer
    repo=Path(__file__).resolve().parents[1]
    if output.exists():raise ValueError('Preserve prior page-title candidate')
    pool_dir=repo/'runs/accuracy-repair-goal-20261113/official-qa-pool-4096-v2-verified/wikitq'
    pool=read_jsonl(pool_dir/'source-samples.jsonl')
    protocol=json.loads((pool_dir/'protocol.json').read_text(encoding='utf-8'))
    if len(pool)!=4096 or digest(pool)!=protocol['sources_hash']:raise ValueError('Official pool changed')
    previous=json.loads((repo/'runs/relative-row-pair-cpu-20261126/preflight.json').read_text(encoding='utf-8'))
    # 上轮已隔离原百题、WikiQA512与既有评测来源；本轮额外排除上轮新百题整表。
    blocked_paths=[repo/p for p in previous['blocked_inputs']]
    blocked_paths.append(repo/'runs/relative-row-pair-ready-20261126/baseline/samples.json')
    blocked=[];bindings={}
    for path in blocked_paths:
        rows=json.loads(path.read_text(encoding='utf-8')) if path.suffix=='.json' else read_jsonl(path)
        blocked.extend({k:s[k] for k in ('id','dataset','table_id','table')} for s in rows)
        bindings[str(path.relative_to(repo))]=sha(path)
    samples,selection=select_sources(pool,blocked,count=100,seed='official-page-title-new-train-pair-20261127')
    cache=repo/'runs/wiki-page-title-cache-20261126'
    registry=json.loads((cache/'registry.json').read_text(encoding='utf-8'))
    if registry['canonical_train_pool_hash']!=digest(pool):raise ValueError('Metadata pool changed')
    parent=repo/'runs/r2-training-pilot-ready-20261123/proposal.json'
    model=json.loads(parent.read_text(encoding='utf-8'))
    token_files={n:sha(tokenizer_path/n) for n in ('tokenizer.json','tokenizer_config.json','vocab.json','merges.txt')}
    if any(model['model_files']['teacher'][n]!=h for n,h in token_files.items()):raise ValueError('Teacher tokenizer differs')
    tokenizer=AutoTokenizer.from_pretrained(tokenizer_path,local_files_only=True)
    configuration=cfg();cases=[];metadata={}
    for sample in samples:
        enriched=load_title(sample,cache/'official-repository',registry)
        path=metadata_path(sample['table_id']);raw=(cache/'official-repository'/path).read_bytes();metadata[path]=raw
        row={'id':sample['id'],'table_id':sample['table_id'],'public_title':enriched['title']};messages={}
        for arm in ('baseline','title'):
            plan_model=ReplayModel([{'operations':[{'op':'Generate_key_rows_abstract'}]}])
            qa_model=ReplayModel([{'answer':['CPU_FIXTURE_ONLY']}])
            if arm=='baseline':
                p=base_prepare(sample,plan_model,configuration,'R2')
                q=base_answer(sample,p,qa_model,configuration,'R2')
            else:
                p=title_prepare(sample,plan_model,configuration,raw,registry)
                q=title_answer(sample,p,qa_model,configuration,raw,registry)
            if p['status']!='prepared' or q['status']!='ok':raise ValueError('Synthetic CPU closure failed')
            msg=p['generation_trace'][0]['messages'];ids=tokenizer.apply_chat_template(msg,tokenize=True,add_generation_prompt=True)
            qa=q['initial_messages'];qa_ids=tokenizer.apply_chat_template(qa,tokenize=True,add_generation_prompt=True)
            messages[arm]=(msg,qa)
            row[arm]={'first_plan_tokens':len(ids),'first_plan_messages_hash':digest(msg),
                'first_plan_input_ids_hash':digest(ids),'whole_table_fixture_qa_tokens':len(qa_ids),
                'whole_table_fixture_qa_messages_hash':digest(qa)}
        for phase,key in ((0,'title'),(1,'table_title')):
            verify_title_only_messages(messages['baseline'][phase],messages['title'][phase],enriched['title'],key)
        cases.append(row)
    output.mkdir(parents=True)
    write_jsonl(output/'samples.jsonl',samples);write_jsonl(output/'cases.jsonl',cases)
    selected_registry={**registry,'files':{p:registry['files'][p] for p in metadata},'cohort_hash':digest(samples)}
    (output/'registry.json').write_text(json.dumps(selected_registry,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    for name,raw in metadata.items():
        path=output/'metadata'/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)
    summary={arm:{'max_first_plan':max(r[arm]['first_plan_tokens'] for r in cases),
        'first_plan_over3584':sum(r[arm]['first_plan_tokens']>3584 for r in cases)} for arm in ('baseline','title')}
    result={'scope':'CPU preparation only; not runtime freeze or accuracy','selection':selection,
        'samples_hash':digest(samples),'cases_hash':digest(cases),'blocked_input_sha256':bindings,
        'teacher_tokenizer_files':token_files,'metadata_blobs':len(metadata),'registry_sha256':sha(output/'registry.json'),
        'candidate_method':method_spec(configuration),'initial_prompt_preflight':summary,
        'same_original_settings_both_arms':True,'relative_protocol_used':False,
        'plan_and_qa_messages_only_title_value_diff_verified':True,
        'synthetic_only':True,'synthetic_plan_fixture_records':200,'synthetic_qa_fixture_records':200,
        'new_model_generations':0,'weight_training':False,'default_changed':False,
        'overbudget_policy':'retain every selected question; never replace/truncate',
        'planned_pair_max_attempts':600,'runtime_and_server_preflight_pending':True,
        'actual_qa_budget_depends_on_future_model_plan':True}
    (output/'preflight.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'selection':selection,'initial_prompt_preflight':summary,'metadata_blobs':len(metadata),'new_model_generations':0},ensure_ascii=False))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--tokenizer',type=Path,required=True);a=p.parse_args();prepare(a.output,a.tokenizer)
