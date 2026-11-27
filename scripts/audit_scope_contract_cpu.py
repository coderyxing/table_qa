"""范围提示候选的CPU输入审计；不自动改预测，不把离线见证计成答对。"""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def main(workspace,output):
    from transformers import AutoTokenizer
    from tableqa.data import digest
    from tableqa import r2_messages,r2_policy_messages,scope_contract
    from tableqa.fixed_context_qa import method_spec as fixed_method
    source=workspace/'runs/accuracy-qa-scale-4096-20261115/final-verified/fetaqa/source-samples.jsonl'
    assert hashlib.sha256(source.read_bytes()).hexdigest()=='8a36f6e22a58298ba264403add3baae50d56e9846a4737809e2bee226e9ae3b7'
    assert not output.exists(),'Preserve existing scope evidence'
    cache=workspace/'runs/hitab-extension-20261117/teacher-tokenizer'
    for name,item in load(cache/'verification.json')['files'].items():
        assert hashlib.sha256((cache/name).read_bytes()).hexdigest()==item['sha256']
    tokenizer=AutoTokenizer.from_pretrained(str(cache),local_files_only=True,trust_remote_code=False)
    count=lambda messages:len(tokenizer.apply_chat_template(messages,tokenize=True,add_generation_prompt=True))
    inventories=[]
    for line in source.read_text(encoding='utf-8').splitlines():
        sample=json.loads(line);assert sample['split']=='train' and sample['dataset']=='fetaqa'
        original=r2_messages.plan_messages(sample)
        policy=r2_policy_messages.plan_messages(sample)
        proposed=scope_contract.plan_messages(sample)
        assert digest(json.loads(policy[1]['content']))==digest(json.loads(proposed[1]['content']))
        inventories.append({'id':sample['id'],'r2_tokens':count(original),'policy_tokens':count(policy),'contract_tokens':count(proposed)})
    assert len(inventories)==4096
    ready=workspace/'runs/fixed-context-qa-ready-20261120'
    assert fixed_method()==load(ready/'proposal.json')['method'],'Default fixed QA identity must remain unchanged'
    cases=load(ready/'cases.json');inputs=[]
    for c in cases:
        if c['action']=='plan_unavailable':continue
        messages,trace=scope_contract.qa_messages(c['public_sample'],c['operations'])
        assert trace==c['execution_trace']
        assert digest(json.loads(messages[1]['content']))==digest(json.loads(c['expected_messages'][1]['content']))
        inputs.append({'id':c['id'],'changed_qa':messages!=c['expected_messages'],'qa_tokens':count(messages),
                       'messages':messages,'fixed_plan_hash':digest(c['operations'])})
    assert sum(c['changed_qa'] for c in inputs)==5
    # 原13391教师选择了按学校分组；只改by为空，展示已有算子的全域总计能力。
    witness=next(c for c in cases if c['id']=='13391')
    operations=deepcopy(witness['operations'])
    groups=[op for op in operations if op.get('op')=='Groupby_or_sortby_column' and op.get('mode')=='groupby']
    assert len(groups)==1 and groups[0]['by']==['c1'];groups[0]['by']=[]
    messages,trace=scope_contract.qa_messages(witness['public_sample'],operations)
    payload=json.loads(messages[1]['content'])
    assert payload['evidence']['rows'][0]['values']==[89,163]
    assert len(payload['source_context']['evidence']['rows'])==9
    report={'method':scope_contract.method_spec(),'scope':'CPU prompt and existing-operation witness; no new model predictions',
            'train_sources':4096,'all_policy_contract_json_payloads_exact':True,
            'budgets':{name:{'max_tokens':max(c[name] for c in inventories),'over3584':sum(c[name]>3584 for c in inventories)}
                       for name in ['r2_tokens','policy_tokens','contract_tokens']},
            'fixed_prepared_plans':len(inputs),'qa_messages_changed':5,'unchanged_qa_messages':13,
            'max_fixed_qa_tokens':max(c['qa_tokens'] for c in inputs),
            'global_scope_witness':{'id':'13391','only_edit':'groupby.by from[c1]to[]','computed_values':[89,163],
                                    'contributing_original_rows':9,'not_model_generated':True},
            'new_model_calls':0,'new_training_records':0,'human_review_complete':0,'accuracy_improvement_proven':False}
    output.mkdir(parents=True)
    save=lambda name,value:(output/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    save('verification.json',report);save('train-input-budget.json',inventories);save('fixed-qa-inputs.json',inputs)
    print(json.dumps(report,ensure_ascii=False))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace',type=Path,default=Path('.'));parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();main(args.workspace.resolve(),args.output.resolve())
