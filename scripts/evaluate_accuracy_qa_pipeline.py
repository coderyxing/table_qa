"""将已验收的官方答案3B适配器接回冻结教师链，只重跑QA。

两组共用同一操作链、R2 QA提示和一次全题修复预算。适配器只沿用B0在原
开发集选出的检查点，不根据操作链或保留集成绩重新选权重。教师阶段成本
来自已有记录，不冒充新测的端到端延迟。本入口不训练、不调用32B。
"""
import argparse
import gc
import hashlib
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import time

from tableqa.accuracy_repair import answer
from tableqa.data import digest,read_jsonl,write_jsonl
from tableqa.evaluation import paired_bootstrap
from tableqa.models import make_model
from tableqa.reporting import compare_freeform
from scripts.run_accuracy_repair import bind,inputs
from scripts.run_accuracy_study import cfg,score,source_hash
from scripts.run_representation_study import filename,load,save
from scripts.verify_representation_study import Recorded,stable_equal,trace_equal,metric_equal


def require(ok,message):
    """身份和验收门槛不能被-O关闭。"""
    if not ok:raise ValueError(message)


def start_ticks(pid):
    """PID结合Linux启动时钟确认实际前序进程，防止PID复用。"""
    try:return Path(f'/proc/{pid}/stat').read_text().rsplit(')',1)[1].split()[19]
    except FileNotFoundError:return None


def verified_b0(root):
    """只接受实际训练及完整CPU验收都成功的B0。"""
    require(load(root/'workflow-status.json')['state']=='official_qa_complete','B0 training incomplete')
    state=load(root/'verification-status.json')
    require(state['state']=='verified','B0 independent verification incomplete')
    report=load(Path(state['report']));require(report['passed'] is True,'B0 verification failed')
    return report


def b0_entry(root):
    """加载实际冻结入口来核对权重字节；当前工作树不能替换它。"""
    path=root/'entry/train_accuracy_qa.py'
    hashes={load(root/ds/'protocol.json')['entry_sha256'] for ds in ['wikitq','tabfact','fetaqa']}
    require(hashes=={hashlib.sha256(path.read_bytes()).hexdigest()},'Frozen B0 entry changed')
    spec=importlib.util.spec_from_file_location('_pipeline_b0_entry',path)
    entry=importlib.util.module_from_spec(spec);sys.modules[spec.name]=entry;spec.loader.exec_module(entry)
    return entry


def preparations(repair,phase,ds,candidate):
    """恢复同一批实际教师计划，检查协议／题目／计划绑定，不重新生成。"""
    root=repair/phase/ds;p,samples=inputs(root)
    verification=load(root/'verification.json')
    require(verification['passed'] and verification['report_hash']==digest(load(root/'report.json')),
            'Teacher phase not independently verified')
    rows=[]
    for i,s in enumerate(samples):
        item=load(root/candidate/'plan'/filename(i,s))
        require(item['sample_hash']==digest(s) and item['binding']==bind(p,s,candidate,'plan'),
                'Teacher preparation binding changed')
        rows.append(item['preparation'])
    return samples,rows


def case_binding(protocol,phase,sample,preparation,name):
    """响应续跑同时绑定训练权重、真实教师准备和完整来源。"""
    return digest([protocol,phase,sample,preparation,name])


def evaluate_group(root,phase,name,samples,preps,model,protocol):
    """逐题保存实际可见消息；上游失败不删题，不额外赠送修复。"""
    rows=[]
    for i,(s,prep) in enumerate(zip(samples,preps)):
        path=root/phase/name/'cases'/filename(i,s);identity=case_binding(protocol,phase,s,prep,name)
        if path.exists():
            item=load(path);require(item['binding']==identity,'Pipeline QA resume differs')
            pred=item['prediction']
        else:
            pred=answer(s,prep,model,cfg(),'R2')
            save(path,{'binding':identity,'sample_hash':digest(s),'preparation_hash':digest(prep),'prediction':pred})
        rows.append(pred)
        save(root/'progress.json',{'phase':phase,'group':name,'index':i+1,'n':len(samples)})
        print(s['dataset'],phase,name,i+1,flush=True)
    path=root/phase/name/'predictions.jsonl';tmp=path.with_suffix('.jsonl.tmp')
    write_jsonl(tmp,rows);tmp.replace(path)


def report_and_verify(root,phase,samples,preps,tokenizer,protocol,official):
    """CPU逐字重放同一教师状态下QA，并按官方／标准口径重算配对成绩。"""
    scored={};replayed=0
    for name in ['base','selected']:
        predictions=read_jsonl(root/phase/name/'predictions.jsonl')
        require([(p['dataset'],p['id']) for p in predictions]==[(s['dataset'],s['id']) for s in samples],
                'Incomplete or reordered pipeline predictions')
        for i,(s,prep,pred) in enumerate(zip(samples,preps,predictions)):
            item=load(root/phase/name/'cases'/filename(i,s))
            require(item['binding']==case_binding(protocol,phase,s,prep,name),'Case binding differs')
            require(item['prediction']==pred,'Combined predictions differ from actual case')
            replay=Recorded(pred['generation_trace'],tokenizer,pred['failure'])
            rebuilt=answer(s,prep,replay,cfg(),'R2');replay.finished()
            stable_equal(rebuilt,pred,['status','failure','answer','initial_messages','common_preparation_hash','method_hash'])
            trace_equal(rebuilt['generation_trace'],pred['generation_trace']);metric_equal(rebuilt['metrics'],pred['metrics'])
            replayed+=1
        scored[name]=score(root/phase,name,samples,official)
    a,am,av=scored['base'];b,bm,bv=scored['selected']
    paired=compare_freeform(a,b,samples,1000,2059) if av is None else paired_bootstrap(av,bv,10000,2059)
    result={'base':am,'selected':bm,'paired':paired,'n':len(samples),'predictions_replayed':replayed,
        'same_teacher_preparations':True,'same_qa_prompt':True,'teacher_chain_supervision':False,
        'teacher_stage_cost_reused':True,'new_end_to_end_latency_measured':False,
        'human_factuality':None,'formal_test':False,'protocol_hash':digest(protocol),'passed':True}
    save(root/phase/'report.json',result)
    return result


def run(args):
    """冻结已选权重和教师链后再开始生成；保留集从不参与选择。"""
    from transformers import AutoTokenizer
    require(__debug__,'Use Python without -O for exact replay')
    verification=verified_b0(args.b0);entry=b0_entry(args.b0)
    entry_sha=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    results={}
    for ds in ['wikitq','tabfact','fetaqa']:
        selection=load(args.b0/ds/'checkpoint-selection.json');adapter=selection['adapter']
        trained=entry.check(args.b0/ds)
        chosen=load(args.repair/'fresh-confirmation'/ds/'selection.json')['candidate']
        phases={phase:preparations(args.repair,phase,ds,chosen) for phase in ['development','fresh-confirmation']}
        p={'method':'fixed-teacher-official-qa-v1','dataset':ds,'source_hash':source_hash(),
           'entry_sha256':entry_sha,'b0_verification_hash':digest(verification),
           'b0_selection_hash':digest(selection),'adapter':adapter,'adapter_hash':entry.adapter_hash(adapter),
           'qa_model':trained['qa_model'],'teacher_candidate':chosen,'qa_preset':'R2',
           'samples_hash':{phase:digest(v[0]) for phase,v in phases.items()},
           'preparations_hash':{phase:digest(v[1]) for phase,v in phases.items()},
           'weight_selection':'reuse frozen B0 original-dev selection; no pipeline or fresh reselection'}
        root=args.root/ds
        if (root/'protocol.json').exists():require(load(root/'protocol.json')==p,'Pipeline protocol changed')
        else:save(root/'protocol.json',p)
        for phase,(samples,_) in phases.items():write_jsonl(root/phase/'samples.jsonl',samples)
        for name in ['base','selected']:
            config=dict(trained['qa_model'])
            if name=='selected':config['adapter']=adapter
            model=make_model(config)
            warmup=model.generate([{'role':'system','content':'Return JSON.'},{'role':'user','content':'Return {"ready":true}.'}])
            save(root/name/f'warmup-{time.time_ns()}.json',warmup)
            for phase,(samples,preps) in phases.items():evaluate_group(root,phase,name,samples,preps,model,p)
            del model;gc.collect()
            import torch
            torch.cuda.empty_cache()
        tok=AutoTokenizer.from_pretrained(trained['qa_model']['model'],local_files_only=True)
        results[ds]={phase:report_and_verify(root,phase,samples,preps,tok,p,args.official)
                     for phase,(samples,preps) in phases.items()}
        require(entry.adapter_hash(adapter)==p['adapter_hash'],'Adapter weights changed during evaluation')
    save(args.root/'report.json',{'passed':True,'datasets':results,'b0_verification_hash':digest(verification)})


def wait_then_run(args):
    """等待特定CPU验收进程成功；退出或失败均停止，不靠状态文件猜仍在跑。"""
    state=load(args.b0/'verification-status.json')
    pid=int((args.b0/'verification-waiter.pid').read_text());ticks=start_ticks(pid)
    if state['state']!='verified':
        require(ticks is not None,'B0 verifier is not alive')
        command=Path(f'/proc/{pid}/cmdline').read_bytes().replace(b'\0',b' ').decode()
        require(str(args.b0/'entry/verify_accuracy_qa_goal.py') in command,'Verifier PID belongs to another process')
    save(args.root/'predecessor.json',{'pid':pid,'start_ticks':ticks,'entry':str(Path(__file__).resolve())})
    while state['state']!='verified':
        require(state['state']!='verification_failed','B0 verifier failed')
        require(ticks is not None and start_ticks(pid)==ticks,'B0 verifier exited without success')
        save(args.root/'workflow-status.json',{'state':'waiting_for_verified_b0','pid':pid,'time':time.time()})
        time.sleep(30);state=load(args.b0/'verification-status.json')
    verified_b0(args.b0)
    while True:
        busy=subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'],text=True).strip()
        if not busy:break
        save(args.root/'workflow-status.json',{'state':'waiting_for_gpu','pids':busy,'time':time.time()});time.sleep(30)
    # 只在开始评测前指定单卡，进程等待阶段没有创建CUDA上下文。
    os.environ['CUDA_VISIBLE_DEVICES']='0'
    save(args.root/'workflow-status.json',{'state':'evaluating_fixed_teacher_qa','time':time.time()})
    run(args)
    save(args.root/'workflow-status.json',{'state':'fixed_teacher_qa_verified','time':time.time()})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['root','b0','repair','official']:p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--wait',action='store_true');args=p.parse_args();args.root.mkdir(parents=True,exist_ok=True)
    try:
        if args.wait:wait_then_run(args)
        else:run(args)
    except Exception as exc:
        save(args.root/'workflow-status.json',{'state':'failed','error':repr(exc),'time':time.time()});raise


if __name__=='__main__':main()
