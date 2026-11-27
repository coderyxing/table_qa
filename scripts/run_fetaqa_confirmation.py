"""FeTaQA独立确认：固定R2教师准备，配对比较原3B与开发预选7B。

此入口单独冻结到8a旧库之外。保留无章节标题的既有实验输入口径；
不混入工作树的上下文修复，不看确认成绩选权重，也不调用正式test。
"""
import argparse
import gc
import hashlib
import importlib.util
from pathlib import Path
import sys
import time

from tableqa.accuracy_repair import prepare, answer, transform_plan
from tableqa.core import TableState
from tableqa.data import digest, read_jsonl, write_jsonl
from tableqa.inference import public, context, system_prompt
from tableqa.models import make_model
from tableqa.operation_language import FOUR_TYPES
from scripts.run_accuracy_study import cfg, source_hash, score
from scripts.run_representation_study import load, save, filename
from scripts.verify_representation_study import Recorded, stable_equal, trace_equal, metric_equal


def require(ok,message):
    if not ok:raise ValueError(message)


def sha(path):
    value=hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda:stream.read(8*1024*1024),b''):value.update(chunk)
    return value.hexdigest()


def adapter_identity(path):
    root=Path(path)
    return digest({n:sha(root/n) for n in ['adapter_config.json','adapter_model.safetensors']})


def code_hashes():
    return {n:sha(Path(__file__).with_name(n)) for n in ['run_fetaqa_confirmation.py','clustered.py']}


def initial_messages(sample):
    """只读公开输入，逐字复现8a R2首次计划提示，用于预算预检。"""
    x=public(sample); settings=cfg(); state=TableState.from_table(x['table'])
    messages=[{'role':'system','content':system_prompt(settings.mode,settings.typed_quantities,
        settings.semantic_extract,settings.tool_demonstrations,FOUR_TYPES)},
        {'role':'user','content':context(x,state,[],settings.mode,settings.compact,settings.evidence,
        settings.max_block,readable_evidence=settings.readable_evidence,operation_protocol=FOUR_TYPES)}]
    return transform_plan(x,messages,'R2')


def freeze(args):
    """只有完整开发验收成功后，才能把预选7B绑定到未见确认题。"""
    from transformers import AutoTokenizer
    root=args.root;require(not (root/'protocol.json').exists(),'Never overwrite confirmation freeze')
    scale=args.scale
    require(load(scale/'queue-status.json')['state']=='development_verified','Scale queue not verified')
    report=load(scale/'report.json');training=load(scale/'training-verification.json')
    require(report['passed'] and report['predictions_replayed']==200 and training['passed'],'Incomplete scale acceptance')
    require(report['selected']['sacrebleu']>report['base']['sacrebleu'],'No original-development primary gain')
    require(training['steps']==512 and training['epoch']==2,'Wrong frozen checkpoint budget')
    old=load(scale/'protocol.json'); baseline=old['baseline_qa_model']
    selected=load(scale/'evaluation-protocol.json')['qa_model']
    require(old['source_hash']==source_hash(),'Execution library differs from development')
    require(sha(Path(selected['adapter'])/'adapter_model.safetensors')==training['weights_sha256'],'Selected weights changed')
    for n,value in old['files'].items():require(sha(scale/n)==value,'Scale frozen input changed')
    require(baseline['model']!=selected['model'],'Expected independent model-scale comparison')
    samples=read_jsonl(args.questions/'fetaqa/samples.jsonl')
    audit=load(args.questions/'isolation-audit.json');independent=load(args.questions/'independent-isolation.json')
    require(audit['passed'] and independent['passed'],'Question isolation not verified')
    require(len(samples)==100 and digest(samples)==audit['datasets']['fetaqa']['samples_hash'],'Question freeze changed')
    require(all(s['dataset']=='fetaqa' and s['split']=='validation' for s in samples),'Use frozen validation only')
    teacher=load(args.repair/'development/fetaqa/protocol.json')['teacher_model']
    tokenizer=AutoTokenizer.from_pretrained(teacher['model'],local_files_only=True)
    budget=[{'id':s['id'],'tokens':len(tokenizer.apply_chat_template(initial_messages(s),tokenize=True,add_generation_prompt=True))} for s in samples]
    arms={name:{'qa_model':model,'adapter_identity':adapter_identity(model['adapter'])}
          for name,model in [('base',baseline),('selected',selected)]}
    root.mkdir(parents=True,exist_ok=True);write_jsonl(root/'samples.jsonl',samples)
    save(root/'protocol.json',{'method':'fetaqa-model-scale-independent-v1','source_hash':source_hash(),
        'code_hashes':code_hashes(),'samples_hash':digest(samples),'n':100,
        'question_isolation_hash':digest(audit),'teacher_model':teacher,'teacher_preset':'R2',
        'qa_preset':'R2','arms':arms,'scale_report_hash':digest(report),'training_verification':training,
        'selection':'7B fixed epoch2; original-development primary point gain; no confirmation tuning',
        'initial_teacher_budget':budget,'formal_test':False,'post_confirmation_tuning_allowed':False,
        'model_summaries':False,'public_context':'same original development protocol; section metadata intervention excluded'})
    print('frozen',{'n':100,'over_budget':sum(x['tokens']>3584 for x in budget),'max_input':max(x['tokens'] for x in budget)},flush=True)


def inputs(root):
    """每阶段检查样本、代码与两个适配器，禁止同路径偷换权重。"""
    p=load(root/'protocol.json');samples=read_jsonl(root/'samples.jsonl')
    require(p['source_hash']==source_hash() and p['code_hashes']==code_hashes(),'Frozen code changed')
    require(p['samples_hash']==digest(samples),'Confirmation samples changed')
    for arm in p['arms'].values():
        require(adapter_identity(arm['qa_model']['adapter'])==arm['adapter_identity'],'Frozen QA weights changed')
    return p,samples


def binding(p,s,stage,name):
    return digest([p,s,stage,name])


def infer(args,stage):
    """先32B准备一次，再按相同准备分别回答；失败也保留为完整记录。"""
    root=args.root;p,samples=inputs(root)
    groups={'R2':{'qa_model':p['teacher_model']}} if stage=='plan' else p['arms']
    for name,arm in groups.items():
        pending=[(i,s) for i,s in enumerate(samples) if not (root/name/stage/filename(i,s)).exists()]
        model=None
        if pending:
            model=make_model(arm['qa_model'])
            save(root/f'warmup-{stage}-{name}-{time.time_ns()}.json',model.generate([
                {'role':'system','content':'Return JSON.'},{'role':'user','content':'Return {"ready":true}.'}]))
        rows=[]
        for i,s in enumerate(samples):
            path=root/name/stage/filename(i,s);identity=binding(p,s,stage,name)
            if path.exists():
                item=load(path);require(item['binding']==identity,'Resume identity differs')
                value=item['preparation' if stage=='plan' else 'prediction']
            else:
                if stage=='plan':value=prepare(s,model,cfg(),'R2')
                else:
                    prior=load(root/'R2/plan'/filename(i,s))
                    require(prior['binding']==binding(p,s,'plan','R2'),'Preparation binding differs')
                    value=answer(s,prior['preparation'],model,cfg(),'R2')
                save(path,{'binding':identity,'preparation' if stage=='plan' else 'prediction':value})
            rows.append(value);save(root/'progress.json',{'stage':stage,'group':name,'index':i+1,'n':100})
            print(stage,name,i+1,flush=True)
        if stage=='qa':write_jsonl(root/name/'predictions.jsonl',rows)
        if model is not None:
            del model;gc.collect()
            import torch
            torch.cuda.empty_cache()


def verify(args):
    """逐字重放100个计划及200个QA，再按原表配对重算主指标。"""
    from transformers import AutoTokenizer
    root=args.root;p,samples=inputs(root);require(__debug__,'Exact replay requires no -O')
    tt=AutoTokenizer.from_pretrained(p['teacher_model']['model'],local_files_only=True)
    preps=[]
    for i,s in enumerate(samples):
        item=load(root/'R2/plan'/filename(i,s));require(item['binding']==binding(p,s,'plan','R2'),'Plan binding differs')
        prep=item['preparation'];recorded=Recorded(prep['generation_trace'],tt,prep['failure'])
        rebuilt=prepare(s,recorded,cfg(),'R2');recorded.finished()
        stable_equal(rebuilt,prep,['status','failure','operations','operation_chain','trace','evidence','condition_audit'])
        trace_equal(rebuilt['generation_trace'],prep['generation_trace']);metric_equal(rebuilt['metrics'],prep['metrics'])
        preps.append(prep)
    scored={}
    for name,arm in p['arms'].items():
        qt=AutoTokenizer.from_pretrained(arm['qa_model']['model'],local_files_only=True)
        rows=read_jsonl(root/name/'predictions.jsonl')
        require([(r['dataset'],r['id']) for r in rows]==[(s['dataset'],s['id']) for s in samples],'Exact prediction coverage required')
        for i,(s,prep,pred) in enumerate(zip(samples,preps,rows)):
            item=load(root/name/'qa'/filename(i,s))
            require(item['binding']==binding(p,s,'qa',name) and item['prediction']==pred,'QA binding differs')
            recorded=Recorded(pred['generation_trace'],qt,pred['failure'])
            rebuilt=answer(s,prep,recorded,cfg(),'R2');recorded.finished()
            stable_equal(rebuilt,pred,['status','failure','answer','initial_messages','common_preparation_hash','method_hash'])
            trace_equal(rebuilt['generation_trace'],pred['generation_trace']);metric_equal(rebuilt['metrics'],pred['metrics'])
        scored[name]=score(root,name,samples,args.repair)
    spec=importlib.util.spec_from_file_location('tableqa.clustered',Path(__file__).with_name('clustered.py'))
    stats=importlib.util.module_from_spec(spec);sys.modules[spec.name]=stats;spec.loader.exec_module(stats)
    a,am,_=scored['base'];b,bm,_=scored['selected'];inputs(root)
    save(root/'report.json',{'passed':True,'base':am,'selected':bm,'paired':stats.paired_freeform(samples,a,b,1000,2078),
        'plans_replayed':100,'qa_replayed':200,'same_teacher_preparations':True,'same_QA_prompt':True,
        'formal_test':False,'human_factuality':None,'scope':'independent confirmation; no subsequent tuning',
        'protocol_hash':digest(p)})


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('phase',choices=['freeze','plan','qa','verify'])
    for name in ['root','questions','scale','repair']:parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args()
    if args.phase=='freeze':freeze(args)
    elif args.phase in ['plan','qa']:infer(args,args.phase)
    else:verify(args)


if __name__=='__main__':main()
