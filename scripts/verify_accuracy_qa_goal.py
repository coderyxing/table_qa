"""官方答案B0的独立CPU验收：训练来源、曝光、权重和逐题可见消息。

验收只重放已保存响应，不重新生成答案。模型选epoch只允许读取原开发集；
新保留集全量计分，失败保留。该报告不证明FeTaQA的人类事实一致性。
"""
import argparse
import hashlib
import importlib.util
import math
from pathlib import Path
import sys
import time

from tableqa.accuracy import direct_preparation
from tableqa.accuracy_repair import answer,official_qa_record
from tableqa.data import digest,read_jsonl,table_fingerprint,write_jsonl
from tableqa.training import prepare_training_data
from tableqa.reporting import compare_freeform
from tableqa.evaluation import paired_bootstrap
from scripts.run_accuracy_study import cfg,score
from scripts.run_representation_study import load,save,filename
from scripts.verify_representation_study import Recorded,stable_equal,trace_equal,metric_equal


def require(condition,message):
    """验收不得被Python的-O选项关闭，失败给出明确原因。"""
    if not condition:raise ValueError(message)


def choose_checkpoint(metrics,primary):
    """从完整开发指标选最优，分数相同取更早epoch；拒绝缺失／非有限分数。"""
    require(bool(metrics),'No checkpoint metrics')
    ordered=sorted(metrics,key=lambda name:int(Path(name).name.split('-')[-1]))
    for name in ordered:
        value=metrics[name].get(primary)
        require(isinstance(value,(int,float)) and math.isfinite(value),'Invalid checkpoint metric: '+name)
    return max(ordered,key=lambda name:metrics[name][primary])


def verify_selection(selection,checkpoint_metrics,primary):
    """重新做开发选择；保留集指标不会传入此函数。"""
    require(selection.get('fresh_used_for_selection') is False,'Fresh set used for checkpoint selection')
    require(selection.get('selection_set')=='original development only','Unexpected checkpoint selection set')
    require(set(selection['candidate_checkpoints'])==set(checkpoint_metrics),'Incomplete checkpoint candidate coverage')
    chosen=choose_checkpoint(checkpoint_metrics,primary)
    require(selection['adapter']==chosen,'Selected checkpoint is not the best original-dev checkpoint')
    require(selection['development_metrics']==checkpoint_metrics[chosen],'Stored selected metrics differ')
    return chosen


def ordered_predictions(samples,predictions):
    """每个冻结题必须恰好有一条预测，不能删除失败或按分数重新排序。"""
    expected=[(s['dataset'],s['id']) for s in samples]
    actual=[(p['dataset'],p['id']) for p in predictions]
    require(len(actual)==len(set(actual)) and actual==expected,'Prediction coverage/order differs')


def frozen_entry(root):
    """使用实际冻结的训练入口检查其身份，不导入当前工作树的后续版本。"""
    path=root/'entry/train_accuracy_qa.py'
    expected={load(root/ds/'protocol.json')['entry_sha256'] for ds in ['wikitq','tabfact','fetaqa']}
    require(len(expected)==1 and hashlib.sha256(path.read_bytes()).hexdigest() in expected,
            'Frozen training entry bytes differ')
    spec=importlib.util.spec_from_file_location('_official_qa_frozen_entry',path)
    module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module
    spec.loader.exec_module(module)
    return module


def finite_adapter(path):
    """LoRA权重逐张量检查非有限值；无需加载3B底座，不占用GPU。"""
    import torch
    from safetensors import safe_open
    n=0;elements=0
    with safe_open(str(path/'adapter_model.safetensors'),framework='pt',device='cpu') as weights:
        for key in weights.keys():
            tensor=weights.get_tensor(key)
            require(bool(torch.isfinite(tensor).all()),'Non-finite adapter tensor: '+key)
            n+=1;elements+=tensor.numel()
    require(n>0,'Empty adapter weights')
    return {'finite_tensors':n,'elements':elements}


def verify_training(root,protocol,tokenizer,entry,excluded_ids,excluded_fingerprints):
    """重建每条官方监督及采样曝光，核实真实epoch和优化器步数。"""
    records=read_jsonl(root/'records.jsonl');sources=read_jsonl(root/'source-samples.jsonl')
    require(len(records)==len(sources)==protocol['n'],'Training source count differs')
    require(digest(sources)==protocol['source_samples_hash'],'Training source hash differs')
    require(len({(s['dataset'],s['id']) for s in sources})==len(sources),'Duplicate training question IDs')
    for s,row in zip(sources,records):
        require(s['split']=='train','Non-train supervision source')
        require(s['table_id'] not in excluded_ids and table_fingerprint(s['table']) not in excluded_fingerprints,
                'Training/evaluation table overlap')
        require(official_qa_record(s,cfg())==row,'Official QA target or visible input differs')
        require(row.get('teacher_chain_supervision') is False,'Unexpected unreviewed chain supervision')
    config=load(root/'train-config.json')
    encoded,expected=prepare_training_data(config,records,tokenizer)
    require(expected==load(root/'training-budget.json'),'Frozen tokenizer/sampling budget differs')
    exposure=load(root/'model/training_exposure.json')
    per_source=expected.pop('source_exposure')
    require(exposure['per_source']==per_source,'Actual training exposure differs')
    for key,value in expected.items():require(exposure['summary'].get(key)==value,'Training summary differs: '+key)
    require(exposure['summary']['gradient_normalization']=='explicit-microbatch-mean-v1','Unexpected gradient normalization')
    require(exposure['summary']['configured_gradient_accumulation_steps']==config['gradient_accumulation_steps'],
            'Actual gradient accumulation differs')
    batch=config['micro_batch']*config['gradient_accumulation_steps']
    require(len(encoded)%batch==0,'Partial effective batch')
    per_epoch=len(encoded)//batch;epochs=config['max_epochs']
    checkpoints=sorted((root/'model').glob('checkpoint-*'),key=lambda p:int(p.name.split('-')[-1]))
    require(len(checkpoints)==epochs,'Missing epoch checkpoints')
    weights={}
    for epoch,path in enumerate(checkpoints,1):
        state=load(path/'trainer_state.json')
        require(state['global_step']==per_epoch*epoch,'Wrong actual optimizer step count')
        require(math.isclose(state['epoch'],epoch,abs_tol=1e-6),'Wrong actual epoch')
        weights[str(path)]={'identity':entry.adapter_hash(str(path)),**finite_adapter(path)}
    history=load(root/'model/training_history.json')
    require(bool(history),'Empty training history')
    for row in history:
        for key in ['loss','grad_norm','train_loss']:
            if key in row:require(math.isfinite(row[key]),'Non-finite training history: '+key)
    require((root/'model/training-summary.json').exists(),'Missing successful training return')
    return {'sources':len(sources),'distinct_tables':len({s['table_id'] for s in sources}),
       'epochs':epochs,'optimizer_steps':per_epoch*epochs,
       'supervised_tokens_per_epoch':expected['supervised_tokens_per_epoch'],'weights':weights}


def verify_eval(root,phase,name,adapter,tokenizer,entry,official,out):
    """实际模型输入逐字核验，完整消费每次返回或异常，最后独立重算标准指标。"""
    folder=root/phase;samples=read_jsonl(folder/'samples.jsonl')
    predictions=read_jsonl(folder/name/'predictions.jsonl');ordered_predictions(samples,predictions)
    metadata=load(folder/name/'metadata.json')
    identity=entry.adapter_hash(adapter)
    require(metadata['adapter']==adapter and metadata['adapter_hash']==identity,'Adapter identity differs')
    require(metadata['samples_hash']==digest(samples),'Evaluation source differs')
    protocol=load(root/'protocol.json')
    require(protocol['evaluation_hashes'][phase]==digest(samples),'Frozen evaluation set differs')
    expected_config=dict(protocol['qa_model'])
    if adapter:expected_config['adapter']=adapter
    require(metadata['model_config']==expected_config,'Evaluated model configuration differs')
    case_files=list((folder/name/'cases').glob('*.json'))
    require(len(case_files)==len(samples),'Missing or duplicate per-question files')
    for i,(s,pred) in enumerate(zip(samples,predictions)):
        item=load(folder/name/'cases'/filename(i,s))
        require(item['sample_hash']==digest(s) and item['prediction']==pred,'Prediction/case identity differs')
        require(item['adapter']==adapter and item['adapter_hash']==identity,'Case adapter differs')
        preparation=direct_preparation(s)
        require(item['preparation']==preparation,'Full-table preparation differs')
        replay=Recorded(pred['generation_trace'],tokenizer,pred['failure'])
        rebuilt=answer(s,preparation,replay,cfg(),'R2');replay.finished()
        stable_equal(rebuilt,pred,['status','answer','failure','initial_messages','common_preparation_hash','method_hash'])
        trace_equal(rebuilt['generation_trace'],pred['generation_trace']);metric_equal(rebuilt['metrics'],pred['metrics'])
    # 对原预测作只读拷贝，在独立目录运行官方评分器，不覆盖原指标缓存。
    local=out/phase;write_jsonl(local/'samples.jsonl',samples);write_jsonl(local/name/'predictions.jsonl',predictions)
    _,metrics,values=score(local,name,samples,official)
    cached=folder/name/'metrics.json'
    if cached.exists():require(load(cached)==metrics,'Cached standard metrics differ')
    save(local/name/'recomputed-metrics.json',metrics)
    return predictions,metrics,values


def start_ticks(pid):
    """同时识别PID和启动时钟，等待时不将PID重用当成原任务仍存活。"""
    try:return Path(f'/proc/{pid}/stat').read_text().rsplit(')',1)[1].split()[19]
    except FileNotFoundError:return None


def wait_for_workflow(root):
    """只等待已确认存活的指定训练控制进程；终态失败不伪装成等待或成功。"""
    state=load(root/'workflow-status.json')
    if state['state']=='official_qa_complete':return
    require(state['state'] not in {'official_qa_failed','predecessor_failed'},'Training predecessor failed')
    pid=int((root/'waiter.pid').read_text());ticks=start_ticks(pid)
    require(ticks is not None,'Training process is missing before verification wait')
    command=Path(f'/proc/{pid}/cmdline').read_bytes().replace(b'\0',b' ').decode()
    require(str(root) in command and 'wait_and_train_accuracy_qa.py' in command,'Unexpected verification predecessor PID')
    save(root/'verification-predecessor.json',{'pid':pid,'start_ticks':ticks})
    while True:
        state=load(root/'workflow-status.json')
        if state['state']=='official_qa_complete':return
        require(state['state'] not in {'official_qa_failed','predecessor_failed'},'Training predecessor failed')
        require(start_ticks(pid)==ticks,'Training predecessor exited without successful terminal state')
        save(root/'verification-status.json',{'state':'waiting_for_official_qa','pid':pid,'time':time.time()})
        time.sleep(30)


def verify_all(args):
    from transformers import AutoTokenizer
    require(load(args.root/'workflow-status.json')['state']=='official_qa_complete','Official QA workflow is not complete')
    require(not args.output.exists(),'Use a new independent verification directory')
    entry=frozen_entry(args.root);excluded_ids=set();excluded_fp=set()
    for base,phase in [(args.repair,'development'),(args.repair,'fresh-confirmation'),(args.prior,'confirmation')]:
        for ds in ['wikitq','tabfact','fetaqa']:
            for s in read_jsonl(base/phase/ds/'samples.jsonl'):
                excluded_ids.add(s['table_id']);excluded_fp.add(table_fingerprint(s['table']))
    result={'passed':False,'human_factuality':None,'new_model_inference':False,'datasets':{},
            'verifier_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    for ds in ['wikitq','tabfact','fetaqa']:
        root=args.root/ds;protocol=entry.check(root);out=args.output/ds
        tok=AutoTokenizer.from_pretrained(protocol['qa_model']['model'],local_files_only=True)
        for phase in ['development','fresh-confirmation']:
            expected=read_jsonl(args.repair/phase/ds/'samples.jsonl')
            require(expected==read_jsonl(root/phase/'samples.jsonl'),'Repair/SFT evaluation split differs')
        training=verify_training(root,protocol,tok,entry,excluded_ids,excluded_fp)
        primary='sacrebleu' if ds=='fetaqa' else 'accuracy'
        checkpoints=sorted(training['weights'],key=lambda s:int(Path(s).name.split('-')[-1]))
        base,bm,bv=verify_eval(root,'development','base',None,tok,entry,args.official,out)
        replayed=len(base)
        metrics={};evaluated={}
        for path in checkpoints:
            value=verify_eval(root,'development',Path(path).name,path,tok,entry,args.official,out)
            evaluated[path]=value;metrics[path]=value[1]
            replayed+=len(value[0])
        selection=load(root/'checkpoint-selection.json')
        require(selection['records_hash']==protocol['records_hash'],'Checkpoint training source differs')
        chosen=verify_selection(selection,metrics,primary);pred,pm,pv=evaluated[chosen]
        samples=read_jsonl(root/'development/samples.jsonl')
        paired=compare_freeform(base,pred,samples,1000,2057) if ds=='fetaqa' else paired_bootstrap(bv,pv,10000,2057)
        expected={'base':bm,'selected':pm,'paired':paired,'teacher_chain_supervision':False,'human_factuality':None}
        require(load(root/'development-comparison.json')==expected,'Development comparison differs')
        fb,fm,fv=verify_eval(root,'fresh-confirmation','base',None,tok,entry,args.official,out)
        sp,sm,sv=verify_eval(root,'fresh-confirmation','selected',chosen,tok,entry,args.official,out)
        replayed+=len(fb)+len(sp)
        samples=read_jsonl(root/'fresh-confirmation/samples.jsonl')
        paired=compare_freeform(fb,sp,samples,1000,2057) if ds=='fetaqa' else paired_bootstrap(fv,sv,10000,2057)
        expected={'base':fm,'selected':sm,'paired':paired,'checkpoint_selection_hash':digest(selection),
                  'human_factuality':None,'formal_test':False}
        require(load(root/'fresh-comparison.json')==expected,'Fresh comparison differs')
        result['datasets'][ds]={'training':training,'fresh':expected,'qa_predictions_replayed':replayed}
        save(out/'report.json',result['datasets'][ds])
        print(ds,'verified',flush=True)
    result['passed']=True;save(args.output/'report.json',result)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,required=True);p.add_argument('--repair',type=Path,required=True)
    p.add_argument('--prior',type=Path,required=True);p.add_argument('--official',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--wait',action='store_true')
    args=p.parse_args()
    # Recorded与旧重放比较器使用assert；拒绝-O，保证这些检查不会被关闭。
    require(__debug__,'Run verification without Python -O')
    try:
        if args.wait:wait_for_workflow(args.root)
        save(args.root/'verification-status.json',{'state':'verifying_official_qa','time':time.time()})
        verify_all(args)
        save(args.root/'verification-status.json',{'state':'verified','report':str(args.output/'report.json'),'time':time.time()})
    except Exception as exc:
        save(args.root/'verification-status.json',{'state':'verification_failed','error':repr(exc),'time':time.time()})
        raise


if __name__=='__main__':main()
