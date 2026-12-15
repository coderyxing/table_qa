"""认证HiTab训练来源上的schema-first CPU预算演练，无真实生成或评分。"""
import argparse
import hashlib
import json
from pathlib import Path

from tableqa.data import read_jsonl,digest
from tableqa.hitab_pipeline import prepare as baseline_prepare
from tableqa.hitab_schema_first import prepare,schema_catalog,identity
from tableqa.models import ReplayModel
from scripts.run_accuracy_study import cfg


def preflight(output):
    from transformers import AutoTokenizer
    repo=Path(__file__).resolve().parents[1]
    if output.exists():raise ValueError('Preserve previous schema-first preview')
    root=repo/'runs/hitab-official-qa-candidate-20261118'
    pool=read_jsonl(root/'sources.jsonl');protocol=json.loads((root/'training-protocol.json').read_text(encoding='utf-8'))
    if len(pool)!=512 or digest(pool)!=protocol['sources_hash'] or any(s['split']!='train' for s in pool):
        raise ValueError('Verified512 HiTab train sources required')
    sources=sorted(pool,key=lambda s:digest(['hitab-schema-first-preview-20261130',s['id']]))[:20]
    folder=repo/'runs/hitab-extension-20261117/teacher-tokenizer'
    parent=json.loads((repo/'runs/r2-training-pilot-ready-20261123/proposal.json').read_text(encoding='utf-8'))
    tokenizer_hashes={n:hashlib.sha256((folder/n).read_bytes()).hexdigest() for n in ('tokenizer.json','tokenizer_config.json','vocab.json','merges.txt')}
    if any(parent['model_files']['teacher'][n]!=h for n,h in tokenizer_hashes.items()):raise ValueError('Retained teacher tokenizer differs')
    tokenizer=AutoTokenizer.from_pretrained(folder,local_files_only=True)
    rows=[]
    for sample in sources:
        original=baseline_prepare(sample,ReplayModel([{'operations':[{'op':'Generate_key_rows_abstract'}]}]),cfg())
        old=original['generation_trace'][0]['messages']
        catalog=schema_catalog(sample);all_ids=[c['id'] for c in catalog['columns']]
        optional=[c for c in all_ids if c not in catalog['mandatory_columns']]
        # 固定列序的一列演练不是按题意挑选，更不是gold选列或可答性证明。
        for strategy,kept in [('all_columns',all_ids),('first_optional',catalog['mandatory_columns']+optional[:1])]:
            plan={'operations':[{'op':'Delete_unrelated_column','keep_columns':kept}]}
            p=prepare(sample,ReplayModel([plan,{'operations':[{'op':'Generate_key_rows_abstract'}]}]),cfg())
            if p['status']!='prepared':raise ValueError('CPU entry failed')
            phases=[{'phase':e['phase'],'tokens':len(tokenizer.apply_chat_template(e['messages'],tokenize=True,add_generation_prompt=True)),
                     'messages_hash':digest(e['messages'])} for e in p['generation_trace']]
            if p['trace'][0]['before']['row_ids']!=p['trace'][0]['after']['row_ids']:raise ValueError('Projection deleted rows')
            rows.append({'id':sample['id'],'strategy':strategy,'kept_columns':kept,'phases':phases,
                         'baseline_first_tokens':len(tokenizer.apply_chat_template(old,tokenize=True,add_generation_prompt=True)),
                         'all_rows_preserved':True,'semantic_adequacy_proven':False})
    summary={}
    for strategy in ('all_columns','first_optional'):
        selected=[r for r in rows if r['strategy']==strategy]
        summary[strategy]={phase:{'max':max(p['tokens'] for r in selected for p in r['phases'] if p['phase']==phase),
            'over3584':sum(p['tokens']>3584 for r in selected for p in r['phases'] if p['phase']==phase)} for phase in ('schema_columns','plan')}
    result={'scope':'20 train CPU fixtures, not model selection/accuracy','source_pool_hash':digest(pool),'samples_hash':digest(sources),
            'teacher_tokenizer_sha256':tokenizer_hashes,
            'method':identity(cfg()),'baseline_max':max(r['baseline_first_tokens'] for r in rows),
            'baseline_over3584':sum(r['baseline_first_tokens']>3584 for r in rows if r['strategy']=='all_columns'),
            'summary':summary,'new_model_generations':0,'default_changed':False,'model_chose_columns':False,
            'first_optional_is_not_sufficient_evidence_claim':True,'actual_qa_budget_not_certified':True}
    output.mkdir(parents=True)
    (output/'cases.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf-8')
    (output/'report.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);preflight(p.parse_args().output)
