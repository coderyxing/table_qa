"""HiTab独立S0官方答案试训：512来源，3B LoRA，seed42，两轮64步。

仅在原零样本开发队列通过验收并退出后启动。保持严格JSON答案格式，
不将离线剥除外壳的答案当成正式预测，不训练未经审核的教师操作链。
"""
import argparse
import hashlib
import json
import math
from pathlib import Path

from tableqa.data import digest, read_jsonl
from tableqa.training import prepare_training_data, train
from tableqa.hitab_training import official_qa_record
from scripts.run_accuracy_study import cfg, source_hash
from scripts.run_representation_study import load, save


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def baseline_verified(root):
    """终态、报告和源码都核对，不把状态文件单独当成模型已经退出。"""
    status=load(root/'queue-status.json');report=load(root/'report.json');verification=load(root/'verification.json')
    if (status['phase']!='development_verified' or verification.get('passed') is not True
        or verification['report_hash']!=digest(report)):
        raise ValueError('Original HiTab development is not verified')
    proc=Path('/proc')/str(status['queue_pid'])/'stat'
    if proc.exists():
        ticks=int(proc.read_text().rsplit(')',1)[1].split()[19])
        if ticks==status['queue_start_ticks']:
            raise ValueError('Original HiTab queue is still live')
    source=Path(__file__).resolve().parents[1]
    for name,expected in load(root/'source/source-manifest.json').items():
        # 唯一公共模块差异是新增的训练隔离与实际曝光计数；QA／执行完全相同。
        if name!='tableqa/training.py' and sha(source/name)!=expected:
            raise ValueError('Shared inference code differs: '+name)
    return report


def freeze(args):
    from transformers import AutoTokenizer
    import peft,accelerate
    root=args.root
    if (root/'training-protocol.json').exists():
        raise ValueError('Preserve HiTab training freeze')
    baseline=baseline_verified(args.baseline)
    audit=load(root/'server-preflight-v2.json');old=load(root/'preparation.json')
    sources=read_jsonl(root/'sources.jsonl');records=read_jsonl(root/'records.jsonl')
    if audit.get('passed') is not True or audit['records_rebuilt']!=512:
        raise ValueError('Official source preflight not complete')
    if digest(records)!=old['records_hash'] or digest(sources)!=old['sources_hash']:
        raise ValueError('Candidate bytes changed')
    if any(official_qa_record(s,cfg())!=r for s,r in zip(sources,records)):
        raise ValueError('Candidate prompt or target differs from current protocol')
    if len(sources)!=len(records) or len(records)!=512:
        raise ValueError('Exactly 512 distinct sources required')
    base=load(args.baseline/'protocol.json');model=base['models']['qa']['model']
    config={'model':model,'seed':42,'sampling_policy':'frozen',
        'frozen_records_sha256':digest(records),'frozen_supervised_tokens_per_epoch':5511,
        'max_seq_length':4096,'lora_rank':32,'lora_alpha':64,'learning_rate':1e-4,
        'answer_weight':1,'micro_batch':1,'gradient_accumulation_steps':16,
        'max_epochs':2,'save_total_limit':2,'loss_balance':'none',
        'training_method_hash':old['record_method_hash'],'record_actual_exposure':True}
    tokenizer=AutoTokenizer.from_pretrained(model,local_files_only=True)
    encoded,budget=prepare_training_data(config,records,tokenizer)
    if len(encoded)!=512 or budget['padding_records']!=0 or budget['supervised_tokens_per_epoch']!=5511:
        raise ValueError('Changed training exposure budget')
    save(root/'train-config.json',config)
    save(root/'training-protocol.json',{'source_hash':source_hash(),'entry_sha256':sha(__file__),
        'records_hash':digest(records),'sources_hash':digest(sources),'config_hash':digest(config),
        'baseline_root':str(args.baseline.resolve()),'baseline_report_hash':digest(baseline),
        'qa_model':base['models']['qa'],'base_identity':base['model_identity']['qa'],
        'server_candidate_audit_hash':digest(audit),'cpu_budget':budget,
        'checkpoints':[32,64],'checkpoint_selection':'original development primary accuracy; ties earlier',
        'test_or_confirmation_used':False,'teacher_chain_supervision':False})


def inputs(root):
    p=load(root/'training-protocol.json');config=load(root/'train-config.json');records=read_jsonl(root/'records.jsonl')
    if p['source_hash']!=source_hash() or p['entry_sha256']!=sha(__file__):
        raise ValueError('Frozen training runtime changed')
    if p['config_hash']!=digest(config) or p['records_hash']!=digest(records):
        raise ValueError('Frozen training inputs changed')
    baseline_verified(Path(p['baseline_root']))
    for name,r in p['base_identity']['files'].items():
        st=(Path(config['model'])/name).stat()
        if st.st_size!=r['size'] or st.st_mtime_ns!=r['mtime_ns']:
            raise ValueError('Frozen base model changed')
    return p,config,records


def run(root):
    _,config,records=inputs(root)
    if (root/'model').exists():
        raise ValueError('Inspect existing training; never restart or overwrite automatically')
    result=train(config,records,root/'model')
    save(root/'model/training-summary.json',result)


def audit(root):
    import torch
    from safetensors import safe_open
    p,config,records=inputs(root);folder=root/'model'
    state=load(folder/'checkpoint-64/trainer_state.json')
    if state['global_step']!=64 or state['epoch']!=2:
        raise ValueError('Incomplete optimizer or epoch budget')
    actual=load(folder/'training_actual_exposure.json')
    if actual['successful_microbatches']!=1024 or actual['optimizer_steps']!=64 or actual['epoch']!=2:
        raise ValueError('Actual training exposure incomplete')
    if len(actual['per_source'])!=512 or any(x['record_exposures']!=2 for x in actual['per_source']):
        raise ValueError('Distinct source exposure differs')
    if sum(x['target_tokens'] for x in actual['per_source'])!=11022:
        raise ValueError('Actual supervised tokens differ')
    expected={x['id']:x['target_tokens']*2 for x in p['cpu_budget']['source_exposure']}
    if {x['id']:x['target_tokens'] for x in actual['per_source']}!=expected:
        raise ValueError('Per-source actual token exposure differs')
    history=load(folder/'training_history.json');losses=[r['loss'] for r in history if 'loss' in r]
    if not losses or any(not math.isfinite(r[k]) for r in history for k in ['loss','grad_norm'] if k in r):
        raise ValueError('Missing or nonfinite loss/gradient history')
    weights={}
    for step in p['checkpoints']:
        path=folder/f'checkpoint-{step}/adapter_model.safetensors';elements=0;nonzero_b=0
        with safe_open(path,framework='pt',device='cpu') as tensors:
            names=list(tensors.keys())
            for name in names:
                value=tensors.get_tensor(name);elements+=value.numel()
                if not torch.isfinite(value).all().item():raise ValueError('Nonfinite adapter tensor')
                if 'lora_B' in name and torch.count_nonzero(value).item():nonzero_b+=1
        if not nonzero_b:raise ValueError('Unchanged zero LoRA B weights')
        weights[str(step)]={'sha256':sha(path),'tensors':len(names),'elements':elements,'nonzero_b':nonzero_b}
    save(root/'training-audit.json',{'passed':True,'source_hash':source_hash(),'weights':weights,
        'actual_microbatches':1024,'actual_distinct_sources':512,'actual_supervised_tokens':11022,
        'optimizer_steps':64,'epochs':2,'loss_entries':len(losses),'first_loss':losses[0],
        'last_loss':losses[-1],'accuracy_measured':False,'test_or_confirmation_used':False})


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('stage',choices=['freeze','train','audit'])
    p.add_argument('--root',type=Path,required=True);p.add_argument('--baseline',type=Path)
    args=p.parse_args()
    if args.stage=='freeze':freeze(args)
    elif args.stage=='train':run(args.root)
    else:audit(args.root)


if __name__=='__main__':main()
