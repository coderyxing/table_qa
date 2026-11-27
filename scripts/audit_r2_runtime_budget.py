"""恢复R2接口的训练侧真实token预算与既有QA训练消息核对，无模型调用。"""
import hashlib
import json
from pathlib import Path
from transformers import AutoTokenizer

from tableqa.data import digest
from tableqa.r2_messages import plan_messages,qa_messages,method_spec
from tableqa.component_feedback import CODES,VERSION
from tableqa.component_messages import dump


def main():
    root=Path(__file__).resolve().parents[1];out=root/'runs/r2-runtime-budget-20261119'
    if (out/'verification.json').exists():raise ValueError('Preserve existing R2 budget evidence')
    directory=root/'runs/accuracy-qa-scale-4096-20261115/final-verified/fetaqa'
    source=directory/'source-samples.jsonl';record_path=directory/'records.jsonl'
    sha=hashlib.sha256(source.read_bytes()).hexdigest()
    if sha!='8a36f6e22a58298ba264403add3baae50d56e9846a4737809e2bee226e9ae3b7':raise ValueError('Training source changed')
    samples=[json.loads(l) for l in source.read_text(encoding='utf-8').splitlines()]
    records=[json.loads(l) for l in record_path.read_text(encoding='utf-8').splitlines()]
    if len(samples)!=len(records) or len(samples)!=4096:raise ValueError('Exact4096sources required')
    tokenizers={};tokenizer_identities={}
    for phase,role in [('plan','teacher'),('qa','qa')]:
        cache=root/f'runs/hitab-extension-20261117/{role}-tokenizer';verified=json.loads((cache/'verification.json').read_text(encoding='utf-8'))
        for name,entry in verified['files'].items():
            if hashlib.sha256((cache/name).read_bytes()).hexdigest()!=entry['sha256']:raise ValueError('Tokenizer changed')
        tokenizer_identities[phase]=verified['revision']
        tokenizers[phase]=AutoTokenizer.from_pretrained(str(cache),local_files_only=True,trust_remote_code=False)
    def count(messages,phase):return len(tokenizers[phase].apply_chat_template(messages,tokenize=True,add_generation_prompt=True))
    rows=[];matched=0
    for i,(sample,record) in enumerate(zip(samples,records)):
        if sample['split']!='train' or record['split']!='train' or record['id']!=sample['id'] or record['source_sample_hash']!=digest(sample):
            raise ValueError('Train source/record binding differs')
        plan=plan_messages(sample);payload=json.loads(plan[1]['content']);repair_lengths=[]
        for code in CODES:
            payload['repair_feedback']={'code':code,'step':7}
            repair_lengths.append(count([plan[0],{'role':'user','content':dump(payload)}],'plan'))
        qa,_=qa_messages(sample,[{'op':'Generate_key_rows_abstract'}])
        if qa!=record['messages']:raise ValueError('Restored full-table QA differs from trained messages: '+sample['id'])
        matched+=1
        qa_payload=json.loads(qa[1]['content']);qa_repairs=[]
        for code in ['JSON_FORMAT','QA_SCHEMA','PARAMETER']:
            qa_payload['repair_feedback']={'code':code}
            qa_repairs.append(count([qa[0],{'role':'user','content':dump(qa_payload)}],'qa'))
        rows.append({'id':sample['id'],'table_hash':digest(sample['table']),
            'plan_initial':count(plan,'plan'),'plan_repair_max':max(repair_lengths),
            'full_table_qa':count(qa,'qa'),'qa_repair_max':max(qa_repairs),'trained_qa_messages_exact':True})
        if (i+1)%1024==0:print(f'checked {i+1}/4096 train sources',flush=True)
    pilot_ids={r['public_sample']['id'] for r in json.loads((root/'runs/row-structure-pair-ready-v3-20261119/public-samples.json').read_text(encoding='utf-8'))}
    def stats(items):
        return {'n':len(items),**{key:{'maximum':max(r[key] for r in items),'over_budget':sum(r[key]>3584 for r in items)}
            for key in ['plan_initial','plan_repair_max','full_table_qa','qa_repair_max']}}
    result={'method':method_spec(),'feedback_version':VERSION,'source_sha256':sha,
            'qa_records_sha256':hashlib.sha256(record_path.read_bytes()).hexdigest(),'tokenizer_revisions':tokenizer_identities,
            'all_train':stats(rows),'previous_pilot_subset':stats([r for r in rows if r['id'] in pilot_ids]),
            'full_table_qa_training_messages_exact':matched,'rows':rows,
            'new_model_calls':0,'new_training_records':0,'accuracy_improvement_proven':False,
            'interpretation':'QA-byte alignment only for full-table condition, not selected-evidence distribution or trained chain student',
            'code_hashes':{p:hashlib.sha256((root/p).read_bytes()).hexdigest() for p in
                ['scripts/audit_r2_runtime_budget.py','tableqa/r2_messages.py','tableqa/r2_legacy_prompts.py','tableqa/component_runtime.py']}}
    out.mkdir(exist_ok=True);(out/'verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k not in ['rows','code_hashes','method']},ensure_ascii=False))


if __name__=='__main__':main()
