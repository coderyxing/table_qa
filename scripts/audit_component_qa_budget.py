"""原train完整表交QA的预算压力检查；不把此路径作为默认回退。"""
import hashlib
import json
from pathlib import Path
from transformers import AutoTokenizer

from tableqa.component_messages import qa_messages,dump,method_spec
from tableqa.component_runtime import predict_component_candidate
from tableqa.models import ReplayModel


def main():
    root=Path(__file__).resolve().parents[1]
    source=root/'runs/accuracy-qa-scale-4096-20261115/final-verified/fetaqa/source-samples.jsonl'
    sha=hashlib.sha256(source.read_bytes()).hexdigest()
    if sha!='8a36f6e22a58298ba264403add3baae50d56e9846a4737809e2bee226e9ae3b7':raise ValueError('Source changed')
    samples=[json.loads(l) for l in source.read_text(encoding='utf-8').splitlines()]
    if len(samples)!=4096 or any(s['split']!='train' for s in samples):raise ValueError('Train only')
    cache=root/'runs/hitab-extension-20261117/qa-tokenizer'
    verified=json.loads((cache/'verification.json').read_text(encoding='utf-8'))
    for name,entry in verified['files'].items():
        if hashlib.sha256((cache/name).read_bytes()).hexdigest()!=entry['sha256']:raise ValueError('Tokenizer changed')
    tokenizer=AutoTokenizer.from_pretrained(str(cache),local_files_only=True,trust_remote_code=False)
    count=lambda messages:len(tokenizer.apply_chat_template(messages,tokenize=True,add_generation_prompt=True))
    operations=[{'op':'Generate_key_rows_abstract'}];rows=[]
    for sample in samples:
        messages,_=qa_messages(sample,operations);payload=json.loads(messages[1]['content']);repairs={}
        # QA错误没有操作步骤号；覆盖JSON、答案schema以及其他参数错误。
        for code in ('JSON_FORMAT','QA_SCHEMA','PARAMETER'):
            payload['repair_feedback']={'code':code}
            repairs[code]=count([messages[0],{'role':'user','content':dump(payload)}])
        rows.append({'id':sample['id'],'initial':count(messages),'repairs':repairs})
    worst=max(rows,key=lambda r:max(r['repairs'].values()))
    sample=next(s for s in samples if s['id']==worst['id'])
    replay=predict_component_candidate(sample,ReplayModel([{'operations':operations}]),
        ReplayModel([{'answer':[]},{'answer':'Synthetic replay only.'}]),tokenizers={'plan':tokenizer,'qa':tokenizer})
    result={'method':method_spec(),'scope':'all train full-table handoff stress case; not automatic fallback or teacher plans',
            'source_sha256':sha,'n':len(rows),'input_budget':3584,'generation_budget':512,
            'max_qa_initial':max(r['initial'] for r in rows),'max_qa_repair':max(max(r['repairs'].values()) for r in rows),
            'initial_overflow_questions':sum(r['initial']>3584 for r in rows),
            'repair_overflow_questions':sum(max(r['repairs'].values())>3584 for r in rows),
            'worst_case_replay':replay,'rows':rows,'new_real_model_calls':0,'new_training_records':0,
            'all_future_model_plans_budget_safe_proven':False,
            'code_hashes':{p:hashlib.sha256((root/p).read_bytes()).hexdigest() for p in
                ['tableqa/component_runtime.py','scripts/audit_component_qa_budget.py','tableqa/component_messages.py']}}
    out=root/'runs/component-qa-budget-20261119';out.mkdir(parents=True,exist_ok=True)
    (out/'verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:result[k] for k in ['n','max_qa_initial','max_qa_repair','initial_overflow_questions','repair_overflow_questions','new_real_model_calls']}))


if __name__=='__main__':main()
