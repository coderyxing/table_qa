"""用真实tokenizer检查保真数组表示能否缓解上下文拒绝；不做新模型推理。

只改变表状态的序列化，逐题还原后必须与原字典完全相等。输出只讨论初始
输入是否装得下，不将“恢复预算”写成执行恢复或答案准确率提升。
"""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path

from tableqa.serialization import array_view,restore_view
from tableqa.data import digest,read_jsonl


def array_messages(messages):
    """与现有ArrayInputModel相同的保真转换，但不调用任何生成后端。"""
    result=deepcopy(messages)
    payload=json.loads(result[1]['content']);before=payload['state']
    payload['state']=array_view(before)
    if restore_view(payload['state'])!=before:raise ValueError('State changed during array conversion')
    result[1]['content']=json.dumps(payload,ensure_ascii=False)
    return result


def main():
    from transformers import AutoTokenizer
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    if args.output.exists():raise ValueError('Preserve previous context audit')
    groups={};rows=[];tokenizers={}
    for phase in ['development','confirmation']:
        for dataset in ['wikitq','tabfact','fetaqa']:
            folder=args.root/phase/dataset
            protocol=json.loads((folder/'protocol.json').read_text())
            for role in ['teacher_model','qa_model']:
                path=protocol[role]['model']
                if path not in tokenizers:tokenizers[path]=AutoTokenizer.from_pretrained(path,local_files_only=True)
            for variant in ['baseline','ABC']:
                group={role:{'n':0,'original_over_budget':0,'array_over_budget':0,'budget_recovered':0,
                             'new_over_budget':0,'original_max':0,'array_max':0} for role in ['teacher_model','qa_model']}
                for item in sorted((folder/variant/'plan').glob('*.json')):
                    record=json.loads(item.read_text());prep=record['preparation']
                    messages=prep['generation_trace'][0]['messages'];converted=array_messages(messages)
                    for role in group:
                        tok=tokenizers[protocol[role]['model']];limit=protocol[role]['max_input_tokens']
                        original=len(tok.apply_chat_template(messages,tokenize=True,add_generation_prompt=True))
                        changed=len(tok.apply_chat_template(converted,tokenize=True,add_generation_prompt=True))
                        g=group[role];g['n']+=1;g['original_over_budget']+=original>limit;g['array_over_budget']+=changed>limit
                        g['budget_recovered']+=original>limit>=changed;g['new_over_budget']+=changed>limit>=original
                        g['original_max']=max(g['original_max'],original);g['array_max']=max(g['array_max'],changed)
                        rows.append({'phase':phase,'dataset':dataset,'variant':variant,'id':prep['id'],
                            'role_tokenizer':role,'messages_hash':digest(messages),'array_messages_hash':digest(converted),
                            'original_tokens':original,'array_tokens':changed,'input_limit':limit,'roundtrip_equal':True})
                groups[phase+'/'+dataset+'/'+variant]=group
    result={'posthoc':True,'model_inference':False,'accuracy_measured':False,
            'scope':'initial plan prompts only; QA tokenizer is an additional count, not a new QA run',
            'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'groups':groups,'rows':rows}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(groups,ensure_ascii=False))


if __name__=='__main__':main()
