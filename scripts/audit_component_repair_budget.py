"""真实32B tokenizer全量检查固定反馈码；原表不裁剪，旧报告不覆盖。"""
import hashlib
import json
from pathlib import Path
import argparse
from transformers import AutoTokenizer

from tableqa.component_feedback import CODES, VERSION
from tableqa.component_messages import dump,plan_messages,method_spec


def main(output_path=None,plan_variant='component'):
    root=Path(__file__).resolve().parents[1]
    output=output_path.resolve() if output_path is not None else root/'runs/component-repair-budget-20261119'
    if (output/'verification.json').exists():raise ValueError('Preserve existing budget evidence; use a new --output directory')
    source=root/'runs/accuracy-qa-scale-4096-20261115/final-verified/fetaqa/source-samples.jsonl'
    sha=hashlib.sha256(source.read_bytes()).hexdigest()
    if sha!='8a36f6e22a58298ba264403add3baae50d56e9846a4737809e2bee226e9ae3b7':raise ValueError('Source changed')
    samples=[json.loads(l) for l in source.read_text(encoding='utf-8').splitlines()]
    if len(samples)!=4096 or any(s['split']!='train' for s in samples):raise ValueError('Train only')
    cache=root/'runs/hitab-extension-20261117/teacher-tokenizer'
    verified=json.loads((cache/'verification.json').read_text(encoding='utf-8'))
    for name,entry in verified['files'].items():
        if hashlib.sha256((cache/name).read_bytes()).hexdigest()!=entry['sha256']:raise ValueError('Tokenizer bytes changed')
    tokenizer=AutoTokenizer.from_pretrained(str(cache),local_files_only=True,trust_remote_code=False)
    def count(messages):return len(tokenizer.apply_chat_template(messages,tokenize=True,add_generation_prompt=True))
    build_messages=plan_messages;selected_spec=method_spec()
    if plan_variant=='row_structure':
        from tableqa.row_structure import plan_messages as row_messages,method_spec as row_spec
        build_messages=lambda sample:row_messages(sample)[0]
        selected_spec=row_spec()
    # 在最坏步骤号位置7枚举全部固定代码；无步骤号/其他个位数也另测边界样例。
    rows=[]
    for i,sample in enumerate(samples):
        messages=build_messages(sample);payload=json.loads(messages[1]['content']);lengths={}
        for code in CODES:
            payload['repair_feedback']={'code':code,'step':7}
            lengths[code]=count([messages[0],{'role':'user','content':dump(payload)}])
        rows.append({'id':sample['id'],'initial':count(messages),'repairs':lengths})
        if (i+1)%1024==0:print(f'verified {i+1}/4096 train inputs',flush=True)
    # 精确保留修改前最长样本的反馈复现，源码取自只读历史包。
    import zipfile,types,sys
    archive=root/'runs/component-runtime-cpu-20261119/evidence.zip'
    with zipfile.ZipFile(archive) as z:old_code=z.read('tableqa/component_messages.py')
    module=types.ModuleType('tableqa._pre_repair_messages');sys.modules[module.__name__]=module
    exec(compile(old_code,'archived_component_messages.py','exec'),module.__dict__)
    longest=max(samples,key=lambda s:count(module.plan_messages(s)))
    old_initial=module.plan_messages(longest);payload=json.loads(old_initial[1]['content'])
    payload['repair_feedback']={'error':'Invalid tuple: '+'ambiguous value '*15,'committed':False,
        'instruction':'Correct the complete JSON using the same supplied evidence.'}
    old_repair=[old_initial[0],{'role':'user','content':json.dumps(payload,ensure_ascii=False,sort_keys=True)}]
    result={'method':selected_spec,'plan_variant':plan_variant,'feedback_version':VERSION,'source_sha256':sha,
            'tokenizer_revision':verified['revision'],'n':len(rows),'codes':list(CODES),
            'initial_max':max(r['initial'] for r in rows),'repair_max':max(max(r['repairs'].values()) for r in rows),
            'repair_over_budget_questions':sum(max(r['repairs'].values())>3584 for r in rows),
            'old_longest_reproduction':{'id':longest['id'],'initial_tokens':count(old_initial),'repair_tokens':count(old_repair),
                                        'scope':'one representative long error; not an exhaustive old worst case'},
            'rows':rows,'qa_repair_budget':'not exhaustively verified for future model-generated evidence',
            'new_model_calls':0,'new_training_records':0,
            'code_hashes':{p:hashlib.sha256((root/p).read_bytes()).hexdigest() for p in
                ['tableqa/component_messages.py','tableqa/component_feedback.py','tableqa/component_runtime.py','tableqa/row_structure.py',
                 'scripts/audit_component_repair_budget.py']}}
    output.mkdir(parents=True,exist_ok=True)
    (output/'verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k not in ['method','rows','code_hashes']},ensure_ascii=False))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path)
    parser.add_argument('--plan-variant',choices=['component','row_structure'],default='component')
    args=parser.parse_args()
    main(args.output,args.plan_variant)
