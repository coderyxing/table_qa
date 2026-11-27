"""原开发集计划因素对照：R1/R2既有教师计划＋同一已验收3B适配器。

不重采教师链、不训练、不访问确认集答案、不允许按题择优或回退。
两因素只在完整开发集层面比较；旧确认集不能作为新选择的独立验证。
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
from scripts.run_accuracy_study import cfg,score,source_hash
from scripts.run_representation_study import load,save,filename
from scripts.verify_representation_study import Recorded,stable_equal,trace_equal,metric_equal


def require(ok,message):
    if not ok:raise ValueError(message)


def file_hash(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def module(path,name):
    """加载实际被冻结的助手；每组协议另绑定它们的文件摘要。"""
    spec=importlib.util.spec_from_file_location(name,path);value=importlib.util.module_from_spec(spec)
    sys.modules[name]=value;spec.loader.exec_module(value);return value


def factor_choice(metrics,key,preferred):
    """只按全开发集选一个方案，不允许逐题或根据参考答案路由。"""
    require(set(metrics)=={'R1','R2'} and preferred in metrics,'Expected both teacher factors')
    best=max(metrics.values(),key=lambda m:m[key])[key]
    return preferred if metrics[preferred][key]==best else next(k for k,m in metrics.items() if m[key]==best)


def verified_model_report(root):
    """分别识别512独立验收及4096逐阶段CPU验收，不伪造二者等价状态。"""
    if (root/'verification-status.json').exists():
        state=load(root/'verification-status.json')
        require(state['state']=='verified','B0 is not independently verified')
        report=load(Path(state['report']))
    else:
        require(load(root/'queue-status.json')['state']=='development_scale_verified','Scale run is not verified')
        report=load(root/'report.json')
        require(report.get('fresh_evaluated') is False and report.get('test_evaluated') is False,
                'Unexpected scale evaluation scope')
        require(set(report.get('datasets',{}))=={'wikitq','tabfact','fetaqa'},'Incomplete scale dataset coverage')
        for ds,item in report['datasets'].items():
            require(item['raw_qa']['passed'] and item['fixed_teacher_qa']['passed'],'Scale CPU audit incomplete: '+ds)
    require(report['passed'] is True,'Model CPU verification failed')
    return report


def start_ticks(pid):
    """绑定实际等待的进程；进程名可包含空格或括号。"""
    try:return Path(f'/proc/{pid}/stat').read_text().rsplit(')',1)[1].split()[19]
    except FileNotFoundError:return None


def wait_for_scale(args):
    """只等待固定规模实验终态；失败或异常退出不启动新推理。"""
    pid=int((args.b0/'queue.pid').read_text());ticks=start_ticks(pid)
    state=load(args.b0/'queue-status.json')
    if state['state']!='development_scale_verified':
        require(ticks is not None,'Scale predecessor is not alive')
        command=Path(f'/proc/{pid}/cmdline').read_bytes().replace(b'\0',b' ').decode()
        require(str(args.b0/'queue.sh') in command,'Scale PID belongs to another process')
    save(args.root/'predecessor.json',{'pid':pid,'start_ticks':ticks,'entry_sha256':file_hash(Path(__file__))})
    while state['state']!='development_scale_verified':
        require(state['state']!='failed','Scale predecessor failed')
        require(ticks is not None and start_ticks(pid)==ticks,'Scale predecessor exited without verified success')
        save(args.root/'queue-status.json',{'state':'waiting_for_scale_verified','pid':pid,'time':time.time()})
        time.sleep(30);state=load(args.b0/'queue-status.json')
    verified_model_report(args.b0)
    uuid=subprocess.check_output(['nvidia-smi','--id=1','--query-gpu=uuid','--format=csv,noheader'],text=True).strip()
    while True:
        rows=subprocess.check_output(['nvidia-smi','--query-compute-apps=gpu_uuid,pid','--format=csv,noheader'],text=True)
        busy=[line for line in rows.splitlines() if line.split(',')[0].strip()==uuid]
        if not busy:break
        save(args.root/'queue-status.json',{'state':'waiting_for_gpu1','pids':busy,'time':time.time()});time.sleep(30)
    os.environ['CUDA_VISIBLE_DEVICES']='1'


def run(args):
    from transformers import AutoTokenizer
    import torch
    require(__debug__,'Exact replay requires Python without -O')
    verified=verified_model_report(args.b0)
    train_path=(args.library or args.b0)/'entry/train_accuracy_qa.py'
    pipeline_path=args.repair/'pipeline-qa-sft/entry/evaluate_accuracy_qa_pipeline.py'
    train=module(train_path,'_factor_train');pipeline=module(pipeline_path,'_factor_pipeline')
    result={}
    for ds in ['wikitq','tabfact','fetaqa']:
        root=args.root/ds;trained=train.check(args.b0/ds)
        selection=load(args.b0/ds/'checkpoint-selection.json');adapter=selection['adapter']
        preferred=load(args.repair/'fresh-confirmation'/ds/'selection.json')['candidate']
        factors={name:pipeline.preparations(args.repair,'development',ds,name) for name in ['R1','R2']}
        require(factors['R1'][0]==factors['R2'][0],'Teacher factors use different questions')
        samples=factors['R1'][0]
        protocol={'method':'teacher-factor-same-trained-qa-v2','dataset':ds,'source_hash':source_hash(),
            'entry_sha256':file_hash(Path(__file__)),'helper_hashes':{'train':file_hash(train_path),'pipeline':file_hash(pipeline_path)},
            'adapter':adapter,'adapter_hash':train.adapter_hash(adapter),'qa_model':trained['qa_model'],
            'training_sources':trained['n'],'training_verification_hash':digest(verified),
            'checkpoint_selection_hash':digest(selection),'samples_hash':digest(samples),
            'preparations_hashes':{name:digest(v[1]) for name,v in factors.items()},
            'qa_preset':'R2','current_teacher':preferred,'evaluation_scope':'original development only',
            'selection':'max dataset primary metric; ties keep current teacher; never per-question routing'}
        if (root/'protocol.json').exists():require(load(root/'protocol.json')==protocol,'Teacher factor protocol changed')
        else:save(root/'protocol.json',protocol)
        model_config=dict(trained['qa_model'],adapter=adapter);model=make_model(model_config)
        save(root/f'warmup-{time.time_ns()}.json',model.generate([{'role':'system','content':'Return JSON.'},{'role':'user','content':'Return {"ready":true}.'}]))
        for name,(_,preps) in factors.items():
            folder=root/name;write_jsonl(folder/'development/samples.jsonl',samples)
            pipeline.evaluate_group(folder,'development','selected',samples,preps,model,protocol)
        del model;gc.collect();torch.cuda.empty_cache()
        tok=AutoTokenizer.from_pretrained(trained['qa_model']['model'],local_files_only=True)
        evaluated={};count=0
        for name,(_,preps) in factors.items():
            folder=root/name/'development';rows=read_jsonl(folder/'selected/predictions.jsonl')
            require([(p['dataset'],p['id']) for p in rows]==[(s['dataset'],s['id']) for s in samples],'Prediction coverage differs')
            for i,(s,prep,pred) in enumerate(zip(samples,preps,rows)):
                item=load(folder/'selected/cases'/filename(i,s))
                require(item['binding']==pipeline.case_binding(protocol,'development',s,prep,'selected') and item['prediction']==pred,
                        'Factor case binding differs')
                replay=Recorded(pred['generation_trace'],tok,pred['failure'])
                rebuilt=answer(s,prep,replay,cfg(),'R2');replay.finished()
                stable_equal(rebuilt,pred,['status','failure','answer','initial_messages','common_preparation_hash','method_hash'])
                trace_equal(rebuilt['generation_trace'],pred['generation_trace']);metric_equal(rebuilt['metrics'],pred['metrics']);count+=1
            evaluated[name]=score(folder,'selected',samples,args.official)
        key='sacrebleu' if ds=='fetaqa' else 'accuracy';metrics={name:v[1] for name,v in evaluated.items()}
        candidate=factor_choice(metrics,key,preferred)
        a,_,av=evaluated['R1'];b,_,bv=evaluated['R2']
        paired=compare_freeform(a,b,samples,1000,2062) if av is None else paired_bootstrap(av,bv,10000,2062)
        require(train.adapter_hash(adapter)==protocol['adapter_hash'],'Adapter changed while evaluating factors')
        result[ds]={'metrics':metrics,'paired_R2_minus_R1':paired,'development_choice':candidate,
            'previous_teacher':preferred,'predictions_replayed':count,'passed':True,'human_factuality':None,
            'same_qa_prompt_and_weights':True,'same_teacher_preparations':False,'teacher_stage_cost_reused':True,
            'formal_test':False,'confirmation_evaluated':False,'per_question_routing':False}
        save(root/'report.json',result[ds]);print(ds,result[ds],flush=True)
    save(args.root/'report.json',{'passed':True,'datasets':result,'scope':'development only'})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['root','b0','repair','official']:p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--library',type=Path);p.add_argument('--wait-scale',action='store_true')
    args=p.parse_args()
    try:
        if args.wait_scale:wait_for_scale(args)
        save(args.root/'queue-status.json',{'state':'evaluating_development_factors','time':time.time()})
        run(args)
        save(args.root/'queue-status.json',{'state':'development_factors_verified','time':time.time()})
    except Exception as exc:
        save(args.root/'failure.json',{'error':repr(exc)})
        save(args.root/'queue-status.json',{'state':'failed','error':repr(exc),'time':time.time()});raise


if __name__=='__main__':main()
