"""CPU构造独立HiTab官方QA候选，报告全部尝试及预算排除，不启动训练。

选训练题使用公开ID哈希；只按隔离、格式和预算验收，直到收集指定数量。
与评测固定题不同，训练来源允许明确报告后跳过超限；不借此更换评测题。
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from tableqa.accuracy_training import preflight_record
from tableqa.data import digest, write_jsonl
from tableqa.hitab import HiTabSource, fingerprints
from tableqa.hitab_training import official_qa_record
from scripts.download_hitab import verify_bytes
from scripts.run_accuracy_study import cfg, source_hash


def prepare(args):
    from transformers import AutoTokenizer
    if args.output.exists():
        raise ValueError('Preserve existing HiTab training candidate')
    if args.n < 100:
        raise ValueError('At least 100 attempted sources required')
    root = args.root
    for entry in json.loads((root/'download-manifest.json').read_text())['files']:
        verify_bytes((root/'raw'/entry['path']).read_bytes(), entry)
    train = HiTabSource(root/'raw','train'); dev = HiTabSource(root/'raw','validation')
    # 对全部官方dev原表独立计算指纹，不读取答案、标注或开发成绩选训练题。
    dev_fp = [fingerprints(dev.raw_table(tid)) for tid in sorted(dev.table_ids)]
    structure = {fp['structure'] for fp in dev_fp}; bags = {fp['cell_bag'] for fp in dev_fp}
    tokenizer = AutoTokenizer.from_pretrained(args.model, local_files_only=True)
    order = sorted(train.records, key=lambda uid:digest([2081,'hitab-official-qa',uid]))
    sources=[]; records=[]; audit=[]; reasons=Counter()
    for uid in order:
        sample = train.sample(uid); fp = sample['_source_fingerprints']; reason=None
        if (sample['table_id'][len('hitab:'):] in dev.table_ids or
            fp['structure'] in structure or fp['cell_bag'] in bags):
            reason = 'official_dev_table_overlap'
        entry = {'id':uid,'table_id':sample['table_id'],'sample_hash':digest(sample)}
        if reason is None:
            record = official_qa_record(sample,cfg())
            text = tokenizer.apply_chat_template(record['messages'], tokenize=False,
                                                add_generation_prompt=True)
            prompt = len(tokenizer.encode(text, add_special_tokens=False))
            target = len(tokenizer.encode(record['target'], add_special_tokens=False))+1
            entry.update(input_tokens=prompt,target_tokens=target)
            if prompt > 3584 or target > 512:
                reason='input_budget' if prompt>3584 else 'target_budget'
            else:
                encoded=preflight_record(record,tokenizer)
                if len(encoded['input_ids']) != prompt+target:
                    raise ValueError('Training boundary differs from preflight')
                entry['supervised_tokens']=target
                sources.append(sample);records.append(record)
        entry['reason']=reason or 'accepted'; reasons[entry['reason']]+=1; audit.append(entry)
        if len(records)==args.n:
            break
    if len(records)<args.n:
        raise ValueError('Insufficient isolated in-budget official train sources')
    args.output.mkdir(parents=True)
    write_jsonl(args.output/'sources.jsonl',sources);write_jsonl(args.output/'records.jsonl',records)
    write_jsonl(args.output/'attempts.jsonl',audit)
    pilot=audit[:100]
    report={'stage':'CPU official QA candidate only; no training or chain approval',
        'source_hash':source_hash(),'record_method_hash':records[0]['training_method_hash'],
        'sources_hash':digest(sources),'records_hash':digest(records),'attempts_hash':digest(audit),
        'records':len(records),'distinct_source_questions':len({s['id'] for s in sources}),
        'distinct_source_tables':len({s['table_id'] for s in sources}),
        'attempted':len(audit),'outcomes':dict(reasons),
        'first_100_attempts':{'n':len(pilot),'outcomes':dict(Counter(r['reason'] for r in pilot)),
                              'scope':'budget/isolation only, not teacher semantic qualification'},
        'max_input_tokens':max(r.get('input_tokens',0) for r in audit if r['reason']=='accepted'),
        'max_target_tokens':max(r.get('target_tokens',0) for r in audit if r['reason']=='accepted'),
        'supervised_tokens':sum(r.get('supervised_tokens',0) for r in audit),
        'excluded_all_official_dev_tables':True,'test_read':False,'seed':2081,
        'tokenizer_files':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in args.model.iterdir()
                           if p.name in {'tokenizer.json','tokenizer_config.json','vocab.json','merges.txt'}},
        'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    (args.output/'preparation.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report),flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--model',type=Path,required=True);p.add_argument('--n',type=int,default=512)
    prepare(p.parse_args())


if __name__=='__main__':main()
