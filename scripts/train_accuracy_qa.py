"""独立官方答案B0对照：512来源／数据集、3B LoRA、原开发集选epoch。

只训练完整原表到答案的QA，不训练未经审核的教师操作链；与S1/S2门槛分开。
可在冻结推理队列结束后运行，不能与占满两张A40的32B模型同时启动。
"""
import argparse
from collections import Counter
import gc
import hashlib
import json
import math
from pathlib import Path
import time

from tableqa.accuracy import direct_preparation
from tableqa.accuracy_repair import answer,official_qa_record,spec
from tableqa.accuracy_training import preflight_record
from tableqa.data import read_jsonl,write_jsonl,digest,table_fingerprint
from tableqa.models import make_model
from tableqa.row_abstracts import validate_answer
from tableqa.training import train,prepare_training_data
from tableqa.reporting import compare_freeform
from tableqa.evaluation import paired_bootstrap
from scripts.run_accuracy_study import cfg,source_hash,score
from scripts.run_representation_study import save,load,filename


def entry_hash():
    """独立入口在冻结包之外，单独绑定其实际字节。"""
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def freeze(args):
    """独立官方标签，无教师轨迹筛选；排除本轮三个数据集全部已用评测表。"""
    from transformers import AutoTokenizer
    # 在GPU空闲前就验证训练依赖，避免长队列结束后才发现环境缺失。
    import peft,accelerate
    excluded_ids=set();excluded_fp=set()
    for phase,base in [('development',args.repair),('fresh-confirmation',args.repair),('confirmation',args.prior)]:
        for ds in ['wikitq','tabfact','fetaqa']:
            for s in read_jsonl(base/phase/ds/'samples.jsonl'):
                excluded_ids.add(s['table_id']);excluded_fp.add(table_fingerprint(s['table']))
    for ds in ['wikitq','tabfact','fetaqa']:
        root=args.root/ds
        if (root/'protocol.json').exists():raise ValueError('Preserve existing official-QA freeze')
        base=load(args.repair/'development'/ds/'protocol.json');model=base['qa_model']['model']
        tokenizer=AutoTokenizer.from_pretrained(model,local_files_only=True)
        candidates=read_jsonl(args.prior/'train-candidates'/(ds+'.jsonl'))
        if any(s['dataset']!=ds or s['split']!='train' for s in candidates):raise ValueError('Official train candidates only')
        if len({s['id'] for s in candidates})!=len(candidates):raise ValueError('Duplicate candidate IDs')
        candidates.sort(key=lambda s:digest([2057,ds,s['id']]))
        rows=[];sources=[];audit=[];labels=Counter()
        for s in candidates:
            reason=None
            if s['table_id'] in excluded_ids or table_fingerprint(s['table']) in excluded_fp:reason='evaluation_table_overlap'
            elif ds=='tabfact' and labels[str(s['reference'])]>=args.n//2:reason='label_quota_filled'
            else:
                try:
                    validate_answer({'answer':s['reference']},s['task'])
                    row=official_qa_record(s,cfg())
                    encoded=preflight_record(row,tokenizer)
                except ValueError as exc:reason=str(exc)
            audit.append({'dataset':ds,'id':s['id'],'excluded':reason})
            if reason:continue
            rows.append(row);sources.append(s);labels[str(s['reference'])]+=1
            if len(rows)==args.n:break
        if len(rows)!=args.n:raise ValueError(f'{ds}: only {len(rows)} valid isolated sources, need {args.n}')
        config=load(Path('configs/student_train.json'))
        config.update(model=model,seed=42,max_epochs=2,save_total_limit=2,learning_rate=1e-4,
             sampling_policy='coverage',training_method_hash=rows[0]['training_method_hash'])
        _,budget=prepare_training_data(config,rows,tokenizer)
        protocol={'method':'official-qa-capacity-v1','dataset':ds,'n':len(rows),
          'source_hash':source_hash(),'entry_sha256':entry_hash(),'records_hash':digest(rows),
          'training_config_hash':digest(config),
          'qa_model':base['qa_model'],'qa_spec':spec('R2',cfg()),'source_samples_hash':digest(sources),
          'teacher_chain_supervision':False,'selection':'seed2057 train only; full-table official answers; tokenizer budget; TabFact balanced labels',
          'distinct_tables':len({s['table_id'] for s in sources}),
          'evaluation_hashes':{phase:digest(read_jsonl(args.repair/phase/ds/'samples.jsonl')) for phase in ['development','fresh-confirmation']},
          'training_complete':False}
        save(root/'protocol.json',protocol);save(root/'train-config.json',config)
        write_jsonl(root/'records.jsonl',rows);write_jsonl(root/'source-samples.jsonl',sources)
        write_jsonl(root/'selection-audit.jsonl',audit);save(root/'training-budget.json',budget)
        for phase in ['development','fresh-confirmation']:
            write_jsonl(root/phase/'samples.jsonl',read_jsonl(args.repair/phase/ds/'samples.jsonl'))
        print(json.dumps({'frozen':ds,'sources':len(rows),'tables':protocol['distinct_tables'],'supervised_tokens':budget['supervised_tokens_per_epoch']}),flush=True)


def check(root):
    """训练与评测前核对入口、依赖源码、记录和超参，禁止隐式换配置续跑。"""
    p=load(root/'protocol.json')
    if p['source_hash']!=source_hash() or p['entry_sha256']!=entry_hash():raise ValueError('Official-QA code changed')
    if digest(read_jsonl(root/'records.jsonl'))!=p['records_hash']:raise ValueError('Training records changed')
    if digest(load(root/'train-config.json'))!=p['training_config_hash']:raise ValueError('Training config changed')
    return p


def adapter_hash(adapter):
    """检查点路径相同不代表权重相同；评测续跑另核对实际适配器字节。"""
    if adapter is None:return None
    path=Path(adapter)
    files=[path/'adapter_config.json',path/'adapter_model.safetensors']
    if not all(p.exists() for p in files):raise ValueError('Incomplete adapter checkpoint')
    return digest({p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in files})


def evaluate(root,phase,name,adapter,official):
    """完整原表读取；只按原开发主指标选择epoch，新保留集从不参与选权重。"""
    p=check(root);folder=root/phase;samples=read_jsonl(folder/'samples.jsonl')
    if digest(samples)!=p['evaluation_hashes'][phase]:raise ValueError('Evaluation samples changed')
    output=folder/name/'predictions.jsonl'
    adapter_identity=adapter_hash(adapter)
    if output.exists():
        previous=load(folder/name/'metadata.json')
        if previous['adapter']!=adapter or previous['adapter_hash']!=adapter_identity:raise ValueError('Adapter changed at existing output')
        return score(folder,name,samples,official)
    model_cfg=dict(p['qa_model'])
    if adapter:model_cfg['adapter']=adapter
    model=make_model(model_cfg)
    warmup=model.generate([{'role':'system','content':'Return JSON.'},{'role':'user','content':'Return {"ready":true}.'}])
    save(folder/name/f'warmup-{time.time_ns()}.json',warmup)
    results=[]
    for i,s in enumerate(samples):
        path=folder/name/'cases'/filename(i,s)
        if path.exists():
            row=load(path)
            if (row['sample_hash']!=digest(s) or row['adapter']!=adapter or
                    row['adapter_hash']!=adapter_identity):raise ValueError('QA evaluation resume changed')
            pred=row['prediction']
        else:
            prep=direct_preparation(s)
            pred=answer(s,prep,model,cfg(),'R2')
            save(path,{'sample_hash':digest(s),'adapter':adapter,'adapter_hash':adapter_identity,
                       'preparation':prep,'prediction':pred})
        results.append(pred)
        print(json.dumps({'dataset':p['dataset'],'phase':phase,'adapter':name,'index':i+1}),flush=True)
    save(folder/name/'metadata.json',{'adapter':adapter,'adapter_hash':adapter_identity,'samples_hash':digest(samples),
             'method':'official-qa-capacity-v1','teacher_chain_supervision':False,'model_config':model_cfg})
    temporary=output.with_suffix('.jsonl.tmp');write_jsonl(temporary,results);temporary.replace(output)
    # 删除本作用域最后一个模型引用，再清缓存，避免与后续训练叠加显存。
    del model;gc.collect()
    import torch
    torch.cuda.empty_cache()
    rows,metrics,values=score(folder,name,samples,official)
    save(folder/name/'metrics.json',metrics)
    return rows,metrics,values


def run(args):
    """先测未适配3B，再训练两个epoch；所有选择只读取原开发集。"""
    for ds in ['wikitq','tabfact','fetaqa']:
        root=args.root/ds;p=check(root)
        base,base_metrics,base_values=evaluate(root,'development','base',None,args.official)
        model_dir=root/'model'
        if not (model_dir/'training-summary.json').exists():
            if model_dir.exists():raise ValueError('Inspect incomplete training; do not overwrite')
            result=train(load(root/'train-config.json'),read_jsonl(root/'records.jsonl'),model_dir)
            save(model_dir/'training-summary.json',result)
            history=load(model_dir/'training_history.json')
            if any(not math.isfinite(r['loss']) for r in history if 'loss' in r):raise ValueError('Non-finite training loss')
            gc.collect()
            import torch
            torch.cuda.empty_cache()
        checkpoints=sorted(model_dir.glob('checkpoint-*'),key=lambda s:int(s.name.split('-')[-1]))
        if len(checkpoints)!=2:raise ValueError('Expected both epoch checkpoints before selection')
        evaluated=[];key='sacrebleu' if ds=='fetaqa' else 'accuracy'
        for checkpoint in checkpoints:
            rows,metrics,values=evaluate(root,'development',checkpoint.name,str(checkpoint),args.official)
            evaluated.append((checkpoint,rows,metrics,values))
        chosen=max(evaluated,key=lambda r:r[2][key])
        selection={'adapter':str(chosen[0]),'development_metrics':chosen[2],
          'selection_set':'original development only','candidate_checkpoints':[str(r[0]) for r in evaluated],
          'rule':'max primary; ties earlier epoch','fresh_used_for_selection':False,'records_hash':p['records_hash']}
        save(root/'checkpoint-selection.json',selection)
        samples=read_jsonl(root/'development/samples.jsonl')
        paired=(compare_freeform(base,chosen[1],samples,1000,2057) if ds=='fetaqa' else paired_bootstrap(base_values,chosen[3],10000,2057))
        save(root/'development-comparison.json',{'base':base_metrics,'selected':chosen[2],'paired':paired,
               'teacher_chain_supervision':False,'human_factuality':None})
        before,bm,bv=evaluate(root,'fresh-confirmation','base',None,args.official)
        after,am,av=evaluate(root,'fresh-confirmation','selected',str(chosen[0]),args.official)
        fresh=read_jsonl(root/'fresh-confirmation/samples.jsonl')
        paired=(compare_freeform(before,after,fresh,1000,2057) if ds=='fetaqa' else paired_bootstrap(bv,av,10000,2057))
        save(root/'fresh-comparison.json',{'base':bm,'selected':am,'paired':paired,
               'checkpoint_selection_hash':digest(selection),'human_factuality':None,'formal_test':False})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('phase',choices=['freeze','run']);p.add_argument('--root',type=Path,required=True)
    p.add_argument('--repair',type=Path);p.add_argument('--prior',type=Path)
    p.add_argument('--official',type=Path);p.add_argument('--n',type=int,default=512)
    args=p.parse_args()
    if args.n<16 or args.n%16:raise ValueError('Use complete effective batches of 16')
    if args.phase=='freeze':freeze(args)
    else:run(args)


if __name__=='__main__':main()
