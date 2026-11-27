"""本地真实tokenizer检查候选提示预算；不调用模型，不截断或丢题。"""
import hashlib
import json
from pathlib import Path

from tableqa.component_messages import plan_messages, qa_messages, method_spec


def main():
    from transformers import AutoTokenizer
    root=Path(__file__).resolve().parents[1]
    source=root/'runs/accuracy-qa-scale-4096-20261115/final-verified/fetaqa/source-samples.jsonl'
    sha=hashlib.sha256(source.read_bytes()).hexdigest()
    if sha!='8a36f6e22a58298ba264403add3baae50d56e9846a4737809e2bee226e9ae3b7':raise ValueError('Source changed')
    tokenizer_dir=root/'runs/hitab-extension-20261117/qa-tokenizer'
    tokenizer=AutoTokenizer.from_pretrained(str(tokenizer_dir),local_files_only=True,trust_remote_code=False)
    count=lambda messages:len(tokenizer.apply_chat_template(messages,tokenize=True,add_generation_prompt=True))
    samples=[json.loads(l) for l in source.read_text(encoding='utf-8').splitlines()]
    if len(samples)!=4096 or any(s['split']!='train' for s in samples):raise ValueError('Train only')
    lengths=[{'id':s['id'],'input_tokens':count(plan_messages(s))} for s in samples]
    fixture=json.loads((root/'runs/component-chain-cpu-20261119/verification.json').read_text(encoding='utf-8'))
    sample={'id':'synthetic-training-table-scope','dataset':'fetaqa','task':'freeform',
            'question':'What is the combined overall record of the displayed Wichita seasons?',
            'title':'Ralph Graham','table':fixture['public_table']}
    qa,trace=qa_messages(sample,fixture['operations'])
    report={'method':method_spec(),'scope':'original train planning inputs; one researcher QA fixture',
            'source_sha256':sha,'tokenizer_hashes':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in tokenizer_dir.glob('*') if p.name in ('tokenizer.json','tokenizer_config.json','vocab.json','merges.txt')},
            'training_questions':len(lengths),'input_budget':3584,'generation_budget':512,
            'maximum_plan_input':max(r['input_tokens'] for r in lengths),
            'over_budget_plan_inputs':sum(r['input_tokens']>3584 for r in lengths),
            'qa_fixture_tokens':count(qa),'qa_fixture_messages':qa,
            'plan_lengths':lengths,'new_model_calls':0,'new_training_records':0,
            'training_inference_alignment':'same shared builders proposed; no real training or inference rollout yet',
            'messages_code_sha256':hashlib.sha256((root/'tableqa/component_messages.py').read_bytes()).hexdigest()}
    output=root/'runs/component-messages-cpu-20261119';output.mkdir(parents=True,exist_ok=True)
    (output/'budget.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:report[k] for k in ['training_questions','maximum_plan_input','over_budget_plan_inputs','qa_fixture_tokens','new_model_calls']}))


if __name__=='__main__':main()
