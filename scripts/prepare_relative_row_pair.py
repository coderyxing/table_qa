"""固定新Wiki训练来源并用真实tokenizer检查两种协议；不运行GPU。

只从既有已验收官方池取题，先排除已用训练/研究来源及既有评测表，
按身份哈希固定100题。模型分数、题型和长度均不用于选题。
"""
import argparse
from dataclasses import replace
import hashlib
import json
from pathlib import Path

from tableqa.accuracy_repair import prepare as baseline_prepare
from tableqa.data import digest, read_jsonl, write_jsonl
from tableqa.fresh_training_sources import select_sources
from tableqa.models import ReplayModel
from tableqa.operation_language import FOUR_TYPES_RELATIVE
from tableqa.relative_rows import prepare as candidate_prepare, identity
from scripts.run_accuracy_study import cfg


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(pool_path, pool_protocol, blocked_paths, tokenizer_path, output, model_protocol):
    """CPU合成轨迹仅用于提取真实入口消息，不构成任何模型正确率。"""
    from transformers import AutoTokenizer
    if output.exists():raise ValueError('Preserve prior candidate preparation')
    pool=read_jsonl(pool_path);protocol=load(pool_protocol)
    if digest(pool)!=protocol['sources_hash'] or len(pool)!=4096:
        raise ValueError('Previously verified official training pool identity differs')
    blocked=[];blocked_manifest={}
    for path in blocked_paths:
        rows=load(path) if path.suffix=='.json' else read_jsonl(path)
        if not isinstance(rows,list):raise ValueError('Blocked source list required')
        # 评测/旧训练文件只抽取隔离身份，不拿题面或答案作选择特征。
        blocked.extend({k:s[k] for k in ('id','dataset','table_id','table')} for s in rows)
        blocked_manifest[str(path)]={'sha256':sha(path),'records':len(rows)}
    samples,selection=select_sources(pool,blocked,count=100,seed='relative-row-fresh-train-pair-20261126')
    model=load(model_protocol)
    token_files={n:sha(tokenizer_path/n) for n in ('tokenizer.json','tokenizer_config.json','vocab.json','merges.txt')}
    if any(model['model_files']['teacher'][n]!=h for n,h in token_files.items()):
        raise ValueError('Tokenizer differs from retained teacher')
    tok=AutoTokenizer.from_pretrained(tokenizer_path,local_files_only=True)
    results={};settings=cfg();candidate_cfg=replace(settings,operation_protocol=FOUR_TYPES_RELATIVE)
    for arm,configuration,fn in [('baseline',settings,lambda s,m,c:baseline_prepare(s,m,c,'R2')),
                                  ('relative',candidate_cfg,candidate_prepare)]:
        counts=[];messages=[]
        for sample in samples:
            p=fn(sample,ReplayModel([{'operations':[{'op':'Generate_key_rows_abstract'}]}]),configuration)
            if p['status']!='prepared':raise ValueError('CPU fixture preparation failed')
            msg=p['generation_trace'][0]['messages']
            encoded=tok.apply_chat_template(msg,tokenize=True,add_generation_prompt=True)
            counts.append(len(encoded));messages.append({'id':sample['id'],'messages_hash':digest(msg),
                'input_ids_hash':digest(encoded),'input_tokens':len(encoded)})
        results[arm]={'first_input_max':max(counts),'first_input_over3584':sum(n>3584 for n in counts),
                      'input_tokens':counts,'messages':messages}
    if any(a['id']!=b['id'] for a,b in zip(results['baseline']['messages'],results['relative']['messages'])):
        raise ValueError('Arms do not use identical source order')
    output.mkdir(parents=True)
    write_jsonl(output/'samples.jsonl',samples)
    report={'scope':'CPU candidate preparation; not frozen GPU deployment or accuracy evidence',
        'samples_hash':digest(samples),'selection':selection,'pool_source_sha256':sha(pool_path),
        'pool_protocol_sha256':sha(pool_protocol),'blocked_inputs':blocked_manifest,
        'parent_model_protocol_sha256':sha(model_protocol),'teacher_tokenizer_files':token_files,
        'initial_prompt_preflight':results,'candidate_method':identity(candidate_cfg),
        'planned_pair_max_new_generations':600,'per_arm_max_generations':300,
        'shared_repairs_per_question_per_arm':1,'input_budget':3584,'output_budget':512,
        'overbudget_policy':'keep all selected sources and failures; never replace or truncate',
        'initial_lengths_only_not_future_repair_budget_guarantee':True,
        'official_authenticity':'inherits hash-bound pool CPU source verification; server canonical recheck still required',
        'weight_training':False,'new_gpu_calls':0,'gpu_started':False,
        'automatic_adoption':False,'confirmation_test_used_for_generation_or_selection':False,
        'protocol_runtime_freeze_and_server_preflight_pending':True}
    (output/'preflight.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'selection':selection,'initial_inputs':{k:{a:b for a,b in v.items() if a not in ('messages','input_tokens')} for k,v in results.items()},'new_gpu_calls':0},ensure_ascii=False))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--pool',type=Path,required=True);p.add_argument('--pool-protocol',type=Path,required=True)
    p.add_argument('--blocked',type=Path,action='append',required=True)
    p.add_argument('--tokenizer',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--model-protocol',type=Path,required=True)
    a=p.parse_args();prepare(a.pool,a.pool_protocol,a.blocked,a.tokenizer,a.output,a.model_protocol)
