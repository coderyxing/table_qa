"""冻结新官方dev来源：先整表隔离并按身份hash取题，再检查真实token长度。

不读取test，不按题意/参考/长度换题；既有方法在此次确认前后均不调参。
本脚本只做CPU替身，不生成模型回答或报告准确率。
"""
import argparse
import json
from pathlib import Path

from tableqa.data import digest,read_jsonl,write_jsonl
from tableqa.hitab import HiTabSource,fingerprints
from tableqa.hitab_pipeline import prepare as original_prepare,answer as original_answer,identity as original_identity
from tableqa.hitab_schema_first import prepare,answer,identity,schema_catalog
from tableqa.models import ReplayModel
from scripts.run_accuracy_study import cfg
from scripts.run_fixed_context_qa import sha

SEED='hitab-schema-independent-new-dev-20261130'


def choose(records,table_fingerprints,blocked_ids,blocked_tables,blocked_fingerprints,train_tables,count=100):
    """此函数只接收身份和表指纹，不接收题面、参考答案或模型输出。"""
    if type(count) is not int or count<1:raise ValueError('Positive count required')
    if len({r['id'] for r in records})!=len(records):raise ValueError('Duplicate official IDs')
    eligible=[]
    for r in records:
        tid=r['table_id'];fp=table_fingerprints[tid]
        if (r['id'] in blocked_ids or tid in blocked_tables or tid in train_tables
                or any(fp[k] in blocked_fingerprints[k] for k in ('structure','cell_bag'))):continue
        eligible.append(r)
    ordered=sorted(eligible,key=lambda r:(digest([SEED,'hitab',r['id']]),r['id']))
    chosen=[];seen_tables=set();seen_fps={k:set() for k in ('structure','cell_bag')}
    for r in ordered:
        tid=r['table_id'];fp=table_fingerprints[tid]
        if tid in seen_tables or any(fp[k] in seen_fps[k] for k in seen_fps):continue
        chosen.append(r['id']);seen_tables.add(tid)
        for k in seen_fps:seen_fps[k].add(fp[k])
        if len(chosen)==count:break
    if len(chosen)!=count:raise ValueError('Insufficient isolated dev tables; never relax isolation')
    return chosen,{'seed':SEED,'official_dev_questions':len(records),'eligible_questions':len(eligible),
        'selected_questions':count,'selected_distinct_tables':len(seen_tables),
        'selection_uses_question_reference_length_or_model_output':False,'one_question_per_content_unique_table':True}


def build(output):
    from transformers import AutoTokenizer
    repo=Path(__file__).resolve().parents[1]
    if output.exists():raise ValueError('Preserve previous validation freeze')
    raw=repo/'runs/hitab-extension-20261117/raw'
    old=json.loads((repo/'runs/hitab-qa-scale-4096-ready-20261123/protocol.json').read_text(encoding='utf-8'))
    raw_hashes={}
    for name in ('train_samples.jsonl','dev_samples.jsonl','tables.zip'):
        actual=sha(raw/'data'/name)
        if actual!=old['files']['raw/data/'+name]:raise ValueError('Official raw source differs')
        raw_hashes[name]=actual
    blocked=[];bindings={}
    for rel in ('runs/hitab-extension-20261117/development/samples.jsonl',
                'runs/hitab-extension-20261117/confirmation/samples.jsonl',
                'runs/hitab-independent-confirmation-20261118/final-verified/samples.jsonl',
                'runs/hitab-official-qa-candidate-20261118/final-verified/evaluation/samples.jsonl'):
        path=repo/rel;blocked.extend(read_jsonl(path));bindings[rel]=sha(path)
    banned_ids={s['id'] for s in blocked};banned_tables={s['table_id'].removeprefix('hitab:') for s in blocked}
    banned_fps={k:{s['_source_fingerprints'][k] for s in blocked} for k in ('structure','cell_bag')}
    train=HiTabSource(raw,'train');dev=HiTabSource(raw,'validation')
    train_fps={tid:fingerprints(train.raw_table(tid)) for tid in sorted(train.table_ids)}
    for fp in train_fps.values():
        for k in banned_fps:banned_fps[k].add(fp[k])
    dev_fps={tid:fingerprints(dev.raw_table(tid)) for tid in sorted(dev.table_ids)}
    # 只把id/table_id复制给选择函数，保证其接口不能访问题面或答案。
    records=[{'id':uid,'table_id':str(r['table_id'])} for uid,r in dev.records.items()]
    chosen,selection=choose(records,dev_fps,banned_ids,banned_tables,banned_fps,train.table_ids)
    samples=[dev.sample(uid) for uid in chosen]
    # 先固定IDs，再构造完整消息；不按后面的长度重选。
    previous=repo/'runs/hitab-schema-study-ready-20261130'
    previous_specs={arm:json.loads((previous/arm/'proposal.json').read_text(encoding='utf-8'))['strategy_spec'] for arm in ('original','selected')}
    methods={'original':original_identity(cfg()),'selected':identity(cfg())}
    if methods!=previous_specs:raise ValueError('Candidate changed after train study')
    parent=json.loads((previous/'original/proposal.json').read_text(encoding='utf-8'))
    toks={};token_files={}
    for role in ('teacher','qa'):
        folder=repo/'runs/hitab-extension-20261117'/('teacher-tokenizer' if role=='teacher' else 'qa-tokenizer')
        token_files[role]={n:sha(folder/n) for n in ('tokenizer.json','tokenizer_config.json','vocab.json','merges.txt')}
        if any(parent['model_files'][role][n]!=h for n,h in token_files[role].items()):raise ValueError('Tokenizer differs')
        toks[role]=AutoTokenizer.from_pretrained(folder,local_files_only=True)
    cases=[]
    for sample in samples:
        projection={'operations':[{'op':'Delete_unrelated_column','keep_columns':[c['id'] for c in schema_catalog(sample)['columns']]}]}
        finish={'operations':[{'op':'Generate_key_rows_abstract'}]};row={'id':sample['id'],'table_id':sample['table_id'],'arms':{}}
        qa_payloads=[]
        for arm in ('original','selected'):
            model=ReplayModel([finish] if arm=='original' else [projection,finish]);qa_model=ReplayModel([{'answer':['CPU_FIXTURE_ONLY']}])
            p=original_prepare(sample,model,cfg()) if arm=='original' else prepare(sample,model,cfg())
            q=original_answer(sample,p,qa_model,cfg()) if arm=='original' else answer(sample,p,qa_model,cfg())
            if p['status']!='prepared' or q['status']!='ok':raise ValueError('CPU actual pipeline failed')
            qa_payloads.append(q['initial_messages']);entries=[]
            for e,role in [(e,'teacher') for e in p['generation_trace']]+[(e,'qa') for e in q['generation_trace']]:
                ids=toks[role].apply_chat_template(e['messages'],tokenize=True,add_generation_prompt=True)
                entries.append({'phase':e['phase'],'messages_hash':digest(e['messages']),'model_role':role,'input_ids_hash':digest(ids),'tokens':len(ids)})
            row['arms'][arm]=entries
        if qa_payloads[0]!=qa_payloads[1]:raise ValueError('All-column fixture QA changed')
        cases.append(row)
    summary={arm:{phase:{'max':max(e['tokens'] for c in cases for e in c['arms'][arm] if e['phase']==phase),
        'over3584':sum(e['tokens']>3584 for c in cases for e in c['arms'][arm] if e['phase']==phase)}
        for phase in sorted({e['phase'] for c in cases for e in c['arms'][arm]})} for arm in ('original','selected')}
    report={'scope':'new official dev independent validation CPU preparation; no model generation/scoring',
        'selection':selection,'samples_hash':digest(samples),'blocked_input_sha256':bindings,'raw_file_sha256':raw_hashes,
        'all_official_train_tables':len(train.table_ids),'train_table_fingerprints_hash':digest(train_fps),
        'methods':methods,'teacher_and_qa_tokenizer_files':token_files,'fixture_budget':summary,
        'test_read':False,'old_development_confirmation_used_for_scoring':False,
        'method_changed_after_train_study':False,'future_qa_and_repair_budget_unknown':True,
        'default_changed':False,'new_model_generations':0,'max_real_attempts':700,
        'adoption_rule':'candidate point estimate improves without isolation/execution defects; CI crossing zero only preliminary; lower>0 reliable for this comparison',
        'confirmation_not_used_for_further_prompt_or_checkpoint_selection':True}
    output.mkdir(parents=True);write_jsonl(output/'samples.jsonl',samples);write_jsonl(output/'cases.jsonl',cases)
    (output/'preflight.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'selection':selection,'samples_hash':digest(samples),'budget':summary},ensure_ascii=False))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);build(p.parse_args().output)
