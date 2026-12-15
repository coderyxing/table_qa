"""20训练来源的实际策略入口/token CPU预检；仅替身响应，不计模型成绩。"""
import argparse
import json
from pathlib import Path

from tableqa.data import digest,read_jsonl,write_jsonl
from tableqa.fresh_training_sources import select_sources
from tableqa.models import ReplayModel
from tableqa.tabfact_reflexion import VARIANTS,synthetic_examples,spec
from scripts.run_fixed_context_qa import sha
from scripts.run_r2_training_pilot import pipeline


def preflight(output,teacher_tokenizer,qa_tokenizer):
    from transformers import AutoTokenizer
    if output.exists():raise ValueError('Preserve prior strategy preflight')
    repo=Path(__file__).resolve().parents[1]
    pool_dir=repo/'runs/accuracy-repair-goal-20261113/official-qa-pool-4096-v2-verified/tabfact'
    pool=read_jsonl(pool_dir/'source-samples.jsonl')
    protocol=json.loads((pool_dir/'protocol.json').read_text(encoding='utf-8'))
    if len(pool)!=4096 or digest(pool)!=protocol['sources_hash']:raise ValueError('Verified pool changed')
    blocked_paths=[repo/'runs/teacher-contract-v3b-20261116/final-verified/tabfact/samples.jsonl',
                   repo/'runs/r2-training-pilot-ready-20261123/samples.json']
    blocked=[]
    for path in blocked_paths:
        blocked.extend(json.loads(path.read_text(encoding='utf-8')) if path.suffix=='.json' else read_jsonl(path))
    samples,selection=select_sources(pool,blocked,count=20,seed='tabfact-strategy-token-preview-20261129',dataset='tabfact')
    parent=json.loads((repo/'runs/r2-training-pilot-ready-20261123/proposal.json').read_text(encoding='utf-8'))
    tokenizers={};identities={}
    for kind,folder in [('teacher',teacher_tokenizer),('qa',qa_tokenizer)]:
        hashes={name:sha(folder/name) for name in ('tokenizer.json','tokenizer_config.json','vocab.json','merges.txt')}
        if any(parent['model_files'][kind][name]!=h for name,h in hashes.items()):raise ValueError('Retained tokenizer differs')
        identities[kind]=hashes;tokenizers[kind]=AutoTokenizer.from_pretrained(folder,local_files_only=True)
    cases=[];simulated_calls=0;specifications={}
    for variant in VARIANTS:
        prepare,answer,settings=pipeline({'method':'tabfact-reflexion-fewshot-train-pilot-v1','variant':variant})
        specifications[variant]=spec(settings,variant)
        for sample in samples:
            # 研究者构造合法空集以演练“允许保持合法空集”，不是模型生成的链。
            marker='CPU_ABSENT_'+digest(sample['id'])
            if any(str(row[0]).casefold()==marker.casefold() for row in sample['table']['rows']):
                raise ValueError('Fixture marker unexpectedly exists')
            operations=[{'op':'Select_key_rows','mode':'filter','column':'c0','cmp':'eq','value':marker,'type':'text'},
                        {'op':'Generate_key_rows_abstract'}]
            prepared=prepare(sample,ReplayModel([{'operations':operations},{'operations':operations}]),settings)
            prediction=answer(sample,prepared,ReplayModel([{'answer':0}]),settings)
            if prepared['status']!='prepared' or prediction['status']!='ok':raise ValueError('Actual CPU strategy entry failed')
            calls=len(prepared['generation_trace'])+len(prediction['generation_trace'])
            if calls>settings.max_repairs+2:raise ValueError('Shared attempt cap exceeded')
            simulated_calls+=calls
            phase_rows=[]
            for entry in prepared['generation_trace']+prediction['generation_trace']:
                kind='qa' if entry['phase']=='qa' else 'teacher'
                ids=tokenizers[kind].apply_chat_template(entry['messages'],tokenize=True,add_generation_prompt=True)
                phase_rows.append({'phase':entry['phase'],'input_tokens':len(ids),
                    'input_ids_hash':digest(ids),'messages_hash':digest(entry['messages'])})
            cases.append({'variant':variant,'id':sample['id'],'table_id':sample['table_id'],
                          'phases':phase_rows,'calls':calls,'reflection':prepared['strategy_reflection']['decision'],
                          'researcher_empty_plan_fixture':True})
    summary={}
    for variant in VARIANTS:
        summary[variant]={}
        for phase in ('plan','strategy_reflection','qa'):
            lengths=[p['input_tokens'] for c in cases if c['variant']==variant for p in c['phases'] if p['phase']==phase]
            if lengths:summary[variant][phase]={'calls':len(lengths),'max_tokens':max(lengths),'over3584':sum(n>3584 for n in lengths)}
    output.mkdir(parents=True)
    write_jsonl(output/'samples.jsonl',samples);write_jsonl(output/'cases.jsonl',cases)
    result={'scope':'20 training-source tokenizer/actual-entry fixture preview only; no accuracy',
        'selection':selection,'samples_hash':digest(samples),'cases_hash':digest(cases),
        'blocked_inputs_sha256':{str(p.relative_to(repo)):sha(p) for p in blocked_paths},
        'candidate_specs':specifications,'tokenizer_files':identities,'phase_token_summary':summary,
        'synthetic_example_proof_hash':digest(synthetic_examples()),'simulated_backend_calls':simulated_calls,
        'source_overlap_with_retained_qa_training':'all20 already in official4096 QA training; not generalization evidence',
        'new_model_generations':0,'weight_training':False,'default_changed':False,'gpu_started':False,
        'future_actual_qa_and_repairs_not_budget_certified':True,'overbudget_policy':'keep all selected sources; no truncation or reselection',
        'gpu_protocol_source_freeze_and_server_preflight_pending':True}
    (output/'report.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'selection':selection,'phase_token_summary':summary,'new_model_generations':0},ensure_ascii=False))
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--teacher-tokenizer',type=Path,required=True);p.add_argument('--qa-tokenizer',type=Path,required=True)
    a=p.parse_args();preflight(a.output,a.teacher_tokenizer,a.qa_tokenizer)
