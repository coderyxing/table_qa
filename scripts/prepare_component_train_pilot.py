"""只冻结20题train候选试跑方案；本脚本没有模型/SSH调用。"""
import hashlib
import json
from pathlib import Path
import re

from tableqa.component_messages import method_spec
from tableqa.data import digest
from tableqa.inference import public


def main():
    root=Path(__file__).resolve().parents[1]
    source=root/'runs/accuracy-qa-scale-4096-20261115/final-verified/fetaqa/source-samples.jsonl'
    source_sha=hashlib.sha256(source.read_bytes()).hexdigest()
    if source_sha!='8a36f6e22a58298ba264403add3baae50d56e9846a4737809e2bee226e9ae3b7':raise ValueError('Source changed')
    samples=[json.loads(l) for l in source.read_text(encoding='utf-8').splitlines()]
    if any(s['split']!='train' for s in samples):raise ValueError('Train only')
    survey=json.loads((root/'runs/training-computation-capacity-20261119/audit.json').read_text(encoding='utf-8'))
    tables={h['table_hash'] for h in survey['candidates'] if re.search(r'\b(overall|record|conference)\b',h['header'],re.I)}
    eligible=[s for s in samples if digest(s['table']) in tables and re.search(r'\b(record|overall)\b',s['question'],re.I)]
    chosen=[];seen=set()
    for sample in sorted(eligible,key=lambda s:digest([2090,'component-train-pilot',s['id']])):
        identity=digest(sample['table'])
        if identity not in seen:chosen.append(sample);seen.add(identity)
        if len(chosen)==20:break
    if len(chosen)!=20:raise ValueError('Expected20 distinct train tables')
    budget=json.loads((root/'runs/component-repair-budget-20261119/verification.json').read_text(encoding='utf-8'))
    if budget['method']!=method_spec():raise ValueError('Prompt identity changed')
    lengths={r['id']:r for r in budget['rows']}
    rows=[{'public_sample':public(s),'source_sample_hash':digest(s),'table_hash':digest(s['table']),
           'input_budget_check':lengths[s['id']]} for s in chosen]
    code=['tableqa/component_runtime.py','tableqa/component_messages.py','tableqa/component_feedback.py',
          'tableqa/component_chain.py','tableqa/component_aggregation.py','tableqa/core.py']
    proposal={'scope':'20 training questions/20 tables feasibility pilot only; not accuracy evaluation',
        'execution_approved':False,'method':method_spec(),'source_sha256':source_sha,
        'selection':{'seed':2090,'eligible_questions':len(eligible),'eligible_tables':len({digest(s['table']) for s in eligible}),
                     'rule':'training header cues plus record/overall question words; hash order, one per table; no reference/score'},
        'samples_hash':digest(rows),'n':20,'max_generation_calls':60,'warmup_calls':0,
        'max_repairs_per_question_shared_between_stages':1,'max_operations':8,
        'input_budget':3584,'generation_budget':512,'seed':42,'precision':'BF16','decode':'greedy',
        'teacher':'/memory/tableqa/models/Qwen2.5-32B-Instruct-5ede1c97',
        'qa_base':'/memory/tableqa/models/Qwen2.5-3B-Instruct-aa8e7253',
        'qa_adapter':'/memory/tableqa/runs/accuracy-qa-scale-4096-20261115/fetaqa/model/checkpoint-512',
        'qa_adapter_identity':'ef8d15882d232c4aecf2e0ec6a367df2226db8bb29164b7bf0a74a05b6154f32',
        'maximum_selected_initial':max(r['input_budget_check']['initial'] for r in rows),
        'maximum_selected_repair':max(max(r['input_budget_check']['repairs'].values()) for r in rows),
        'source_hashes':{p:hashlib.sha256((root/p).read_bytes()).hexdigest() for p in code},
        'checks_required_before_launch':['server/source/model identity and idle GPUs','independent frozen source entry',
                                         'actual token IDs and failed attempts archived'],
        'success_criteria':['20 complete records including failures','all returned plans independently replayed',
                            'row domain and component semantics reviewed, unresolved cases left pending',
                            'no reference into model; no training, automatic expansion or confirmation/test'],
        'training_approved':False,'accuracy_improvement_claim_allowed':False}
    proposal['proposal_hash']=digest(proposal)
    out=root/'runs/component-train-pilot-proposal-20261119';out.mkdir(parents=True,exist_ok=True)
    for name,value in [('proposal.json',proposal),('public-samples.json',rows)]:
        (out/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:proposal[k] for k in ['proposal_hash','n','max_generation_calls','maximum_selected_initial','maximum_selected_repair','execution_approved']}))


if __name__=='__main__':main()
