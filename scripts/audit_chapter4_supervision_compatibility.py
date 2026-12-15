"""在冻结v6协议中检查既有L4轨迹可否原样编译各组，不代表新推理成绩。"""
import argparse
from collections import Counter
import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import sys


def main(root,tables,tokenizer_path):
    os.environ['CUDA_VISIBLE_DEVICES']=''
    os.environ['HF_HUB_OFFLINE']='1'
    output=root/'audit-result'
    if output.exists():raise FileExistsError(output)
    manifest=json.loads((root/'input-manifest.json').read_text())
    for name,expected in manifest.items():
        if hashlib.sha256((root/name).read_bytes()).hexdigest()!=expected:raise ValueError('Frozen audit input differs: '+name)
    sys.path.insert(0,str(root/'source'))
    from tableqa.chapter4 import materialize,supervision
    from tableqa.data import digest,read_jsonl
    from tableqa.longtable import Protocol
    from transformers import AutoTokenizer
    if not Path(sys.modules['tableqa'].__file__).resolve().is_relative_to((root/'source').resolve()):
        raise ValueError('Wrong inference source loaded')
    require_version='4.0.1'
    if version('databench-eval')!=require_version:raise ValueError('Original official evaluator version required')
    tok=AutoTokenizer.from_pretrained(str(tokenizer_path),local_files_only=True,trust_remote_code=False)
    tokenizer_identity=json.loads((root/'tokenizer-identity.json').read_text())
    for name,entry in tokenizer_identity['files'].items():
        if hashlib.sha256((tokenizer_path/name).read_bytes()).hexdigest()!=entry['sha256']:raise ValueError('Original tokenizer differs')
    samples=read_jsonl(root/'samples.jsonl');accepted=read_jsonl(root/'accepted-trajectories.jsonl')
    original=read_jsonl(root/'records.jsonl');lookup={s['id']:s for s in samples}
    if len(accepted)!=114 or len({r['id'] for r in accepted})!=114:raise ValueError('Original accepted cohort changed')
    if any(s['dataset']!='databench' or s['split']!='train' for s in samples):raise ValueError('Only original train allowed')
    variants={'L0':Protocol('L0'),'L2':Protocol('L2'),'L3':Protocol('L3'),'L4':Protocol('L4'),
              'L4_no_probe':Protocol('L4','no_probe'),'L4_generic_feedback':Protocol('L4','generic_feedback'),
              'L4_no_repair_training':Protocol('L4','no_repair_training')}
    rows={k:[] for k in variants};source_sets={k:[] for k in variants};errors={k:Counter() for k in variants};cases=[]
    lengths={k:[] for k in variants};supervised={k:0 for k in variants};table_sha={};current_id=None;table=None
    for prediction in accepted:
        sample=lookup[prediction['id']]
        if current_id!=sample['table_id']:
            table=materialize(sample,tables)['table'];current_id=sample['table_id']
            table_sha[current_id]=hashlib.sha256((tables/current_id/'all.parquet').read_bytes()).hexdigest()
        full={**sample,'table':table};case={'id':sample['id'],'table_id':current_id,'groups':{}}
        for name,protocol in variants.items():
            try:
                records=supervision(full,prediction,tok,protocol)
                if not records:raise ValueError('Empty supervision')
                token_stats=[]
                for record in records:
                    prompt=tok.apply_chat_template(record['messages'],tokenize=True,add_generation_prompt=True)
                    complete=tok.apply_chat_template(record['messages']+[{'role':'assistant','content':record['target']}],
                                                     tokenize=True,add_generation_prompt=False)
                    if complete[:len(prompt)]!=prompt:raise ValueError('Training prompt boundary differs')
                    token_stats.append({'prompt':len(prompt),'full':len(complete),'target':len(complete)-len(prompt)})
                rows[name].extend(records);source_sets[name].append(sample['id']);lengths[name].extend(token_stats)
                supervised[name]+=sum(s['target'] for s in token_stats)
                case['groups'][name]={'compilable':True,'records':len(records)}
            except (ValueError,TypeError,KeyError,StopIteration,RuntimeError) as exc:
                error=f'{type(exc).__name__}: {exc}';errors[name][error]+=1
                case['groups'][name]={'compilable':False,'records':0,'error':error}
        cases.append(case)
    # 完整L4必须逐条复现旧346记录，其他组结果才有共同参照。
    if rows['L4']!=original:raise ValueError('Original L4 supervision not exactly reproduced')
    common=set(source_sets['L0'])
    for name in ('L2','L3','L4'):common &= set(source_sets[name])
    groups={name:{'attempted_sources':114,'compilable_sources':len(source_sets[name]),'records':len(rows[name]),
        'errors':dict(errors[name]),'full_sequence_max':max((r['full'] for r in lengths[name]),default=None),
        'full_sequence_over4096':sum(r['full']>4096 for r in lengths[name]),
        'supervised_tokens_by_chat_template':supervised[name]} for name in variants}
    report={'kind':'supervision transfer compatibility only; not inference ablation scores',
        'source_cohort':'114 original L4 weak-answer-selected train sources; selection favors prior L4 success',
        'groups':groups,'L1':'unmodified base; no supervised adapter records',
        'common_sources_L0_L2_L3_L4':len(common),'original_L4_records_exact':True,
        'original_L4_record_hash':digest(original),'selected_table_sha256':table_sha,
        'databench_eval_version':require_version,'new_real_model_calls':0,'weight_training':False,
        'records_are_final_training_approved':False,'default_changed':False,'requires_new_fair_cohort_for_main_comparison':True}
    output.mkdir()
    for name,value in [('report',report),('cases',cases),('source-sets',source_sets)]:
        (output/f'{name}.json').write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')
    for name,records in rows.items():
        (output/f'{name}-records.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in records))
    print(json.dumps(report,ensure_ascii=False))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,required=True);parser.add_argument('--tables',type=Path,required=True)
    parser.add_argument('--tokenizer',type=Path,required=True)
    args=parser.parse_args();main(args.root.resolve(),args.tables.resolve(),args.tokenizer.resolve())
