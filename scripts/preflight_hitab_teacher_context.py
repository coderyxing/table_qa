"""只在原HiTab开发100题检查教师上下文候选，不读确认答案或调用模型。

逐题由真实入口重建消息、反解还原原公开载荷，再用固定32B tokenizer
比较长度；修正旧摘要交接文本与坐标压缩合并登记，不能分别归因准确率。
"""
import argparse
from copy import deepcopy
import hashlib
from itertools import islice
import json
from pathlib import Path

from tableqa.data import digest,read_jsonl,write_jsonl
from tableqa.hitab_coordinates import restore
from tableqa.hitab_teacher_context import prepare,identity,OLD_CONTRACT,NEW_CONTRACT
from tableqa.models import ReplayModel
from scripts.run_accuracy_study import cfg,source_hash


def main():
    from transformers import AutoTokenizer
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    args=p.parse_args();root=args.root
    if args.output.exists():raise ValueError('Preserve teacher context preflight')
    samples=read_jsonl(root/'development/samples.jsonl')
    freeze=json.loads((root/'question-freeze.json').read_text())
    if digest(samples)!=freeze['samples_hashes']['development']:raise ValueError('Development questions changed')
    # 原导出按development、confirmation顺序写入；只解析前100个开发记录。
    with (root/'budget-prompts-v3.jsonl').open(encoding='utf-8') as stream:
        prior=[json.loads(line) for line in islice(stream,len(samples))]
    if (len(prior)!=len(samples) or any(r['phase']!='development' for r in prior)
        or {r['id'] for r in prior}!={s['id'] for s in samples}):
        raise ValueError('Expected the fixed development prompt prefix only')
    old={r['id']:r for r in prior}
    tokenizer_root=root/'teacher-tokenizer'
    verification=json.loads((tokenizer_root/'verification.json').read_text())
    for name,record in verification['files'].items():
        if hashlib.sha256((tokenizer_root/name).read_bytes()).hexdigest()!=record['sha256']:
            raise ValueError('Verified official tokenizer changed')
    tok=AutoTokenizer.from_pretrained(tokenizer_root,local_files_only=True)
    rows=[];exports=[]
    for sample in samples:
        # Replay仅用于捕获真实入口的首次消息；不保存虚构预测或训练轨迹。
        scaffold=prepare(sample,ReplayModel([{'operations':[{'op':'Generate_key_rows_abstract'}]}]),cfg())
        candidate=scaffold['generation_trace'][0]['messages'];baseline=old[sample['id']]['plan_messages']
        old_payload=json.loads(baseline[1]['content']);new_payload=json.loads(candidate[1]['content'])
        if restore(new_payload,sample['_hitab']['raw_width'])!=old_payload:
            raise ValueError('Candidate changed public input information')
        contract=deepcopy(baseline)
        contract[0]['content']=contract[0]['content'].replace(OLD_CONTRACT,NEW_CONTRACT)
        lengths={name:len(tok.apply_chat_template(messages,tokenize=True,add_generation_prompt=True))
                 for name,messages in [('baseline',baseline),('contract_only',contract),('candidate',candidate)]}
        rows.append({'id':sample['id'],**lengths,'payload_roundtrip_equal':True})
        exports.append({'id':sample['id'],'phase':'development','plan_messages':candidate})
    args.output.mkdir(parents=True)
    write_jsonl(args.output/'prompts.jsonl',exports)
    report={'stage':'CPU teacher input preflight only; no model scores','n':len(rows),'source_hash':source_hash(),
        'method':identity(cfg()),'qa_protocol_changed':False,'confirmation_read':False,'model_calls':0,
        'groups':{name:{'over_3584':sum(r[name]>3584 for r in rows),'max':max(r[name] for r in rows)}
                  for name in ['baseline','contract_only','candidate']},
        'rows':rows,'samples_hash':digest(samples),
        'prompts_sha256':hashlib.sha256((args.output/'prompts.jsonl').read_bytes()).hexdigest()}
    (args.output/'preflight.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k not in ['rows','method']}))


if __name__=='__main__':main()
