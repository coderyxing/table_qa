"""修复后独立实验：R1数组、R2保守计划与单任务QA；不改写旧确认集。

旧开发集仅作方法开发，新100表确认集在推理前冻结并排除旧开发／确认及训练
表指纹。基线若来自旧实验则明确标注历史复用，不能当作新代码的精确消融。
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import time

from tableqa.accuracy import ARMS,select_confirmation
from tableqa.accuracy_repair import METHOD,PRESETS,spec,prepare,answer
from tableqa.data import adapt,digest,read_jsonl,write_jsonl,table_fingerprint
from tableqa.models import make_model
from tableqa.evaluation import paired_bootstrap,quantile
from tableqa.reporting import compare_freeform
from scripts.run_accuracy_study import cfg,source_hash,score
from scripts.run_representation_study import load,save,filename
from scripts.verify_representation_study import Recorded,stable_equal,trace_equal,metric_equal


def freeze(args):
    """复用旧开发题做开发，新增确认题在看分前冻结，不访问test。"""
    source=source_hash()
    for ds in ARMS:
        old=args.prior/'development'/ds;samples=read_jsonl(old/'samples.jsonl')
        oldp=load(old/'protocol.json');root=args.root/'development'/ds
        if (root/'protocol.json').exists():raise ValueError('Preserve existing repair freeze')
        oldreport=load(old/'report.json');verified=load(old/'verification.json')
        if not verified['passed'] or verified['report_hash']!=digest(oldreport):raise ValueError('Prior baseline not verified')
        baseline=read_jsonl(old/'baseline/predictions.jsonl')
        p={'method':METHOD,'phase':'development','dataset':ds,'samples_hash':digest(samples),'n':len(samples),
           'source_hash':source,'teacher_model':oldp['teacher_model'],'qa_model':oldp['qa_model'],
           'historical_baseline_hash':digest(baseline),'historical_baseline_source':str(old),
           'historical_baseline_numeric_policy':'pre-fix; compare as combined repair, not numeric-only effect',
           'presets':['R1','R2'],'specs':{v:spec(v,cfg()) for v in PRESETS},'training_complete':False}
        save(root/'protocol.json',p);write_jsonl(root/'samples.jsonl',samples)
        write_jsonl(root/'baseline/predictions.jsonl',baseline)
        prior=samples+read_jsonl(args.prior/'confirmation'/ds/'samples.jsonl')
        if ds=='wikitq':
            raw=args.prior/'wikitq-complete'
            candidates=adapt(ds,raw/'data/random-split-1-dev.tsv','validation',raw)
            training=adapt(ds,raw/'data/random-split-1-train.tsv','train',raw)
            index={'table_ids':sorted({s['table_id'] for s in training}),
                   'fingerprints':sorted({table_fingerprint(s['table']) for s in training})}
        else:
            candidates=read_jsonl(args.extensions/(ds+'-candidates.jsonl'))
            index=load(args.extensions/(ds+'-train-index.json'))
        fresh=select_confirmation(candidates,prior,index,n=100,seed=2056)
        target=args.root/'fresh-confirmation'/ds
        new=dict(p,phase='fresh-confirmation',samples_hash=digest(fresh),n=len(fresh),presets=[],
                  prior_samples_hash=digest(prior),train_index_hash=digest(index))
        new.pop('historical_baseline_hash');new.pop('historical_baseline_source')
        save(target/'protocol.json',new);write_jsonl(target/'samples.jsonl',fresh)
        save(target/'isolation-audit.json',{'passed':True,'train_and_prior_id_overlap':0,
             'train_and_prior_fingerprint_overlap':0,'samples_hash':digest(fresh),'prior_hash':digest(prior)})


def inputs(root):
    p=load(root/'protocol.json');samples=read_jsonl(root/'samples.jsonl')
    if p['source_hash']!=source_hash() or p['samples_hash']!=digest(samples):raise ValueError('Frozen source/sample identity changed')
    return p,samples


def bind(p,s,preset,stage):
    return digest({'protocol':p,'sample':s,'preset':spec(preset,cfg()),'stage':stage})


def infer(root,presets,stage):
    """同一角色每阶段只加载一次；断点以带身份的完整题文件为准。"""
    p,samples=inputs(root)
    if p['phase']=='fresh-confirmation':
        selection=load(root/'selection.json')
        if selection['source_hash']!=source_hash() or selection['fresh_samples_hash']!=p['samples_hash']:
            raise ValueError('Fresh selection identity changed')
        if set(presets)-{'R0',selection['candidate']}:raise ValueError('Unregistered fresh confirmation arm')
    pending=[]
    for v in presets:
        for i,s in enumerate(samples):
            path=root/v/stage/filename(i,s);identity=bind(p,s,v,stage)
            if path.exists():
                if load(path)['binding']!=identity:raise ValueError('Resume identity differs')
            else:pending.append((v,i,s,path,identity))
    if pending:
        model=make_model(p['teacher_model' if stage=='plan' else 'qa_model'])
        warm=model.generate([{'role':'system','content':'Return a JSON object.'},{'role':'user','content':'Return {"ready":true}.'}])
        save(root/(f'warmup-{stage}-{time.time_ns()}.json'),warm)
        for v,i,s,path,identity in pending:
            if stage=='plan':value=prepare(s,model,cfg(),v)
            else:
                previous=load(root/v/'plan'/filename(i,s))
                if previous['binding']!=bind(p,s,v,'plan'):raise ValueError('Plan identity differs')
                value=answer(s,previous['preparation'],model,cfg(),v)
            save(path,{'binding':identity,'sample_hash':digest(s),'preparation' if stage=='plan' else 'prediction':value})
            save(root/'progress.json',{'stage':stage,'preset':v,'index':i+1,'n':len(samples)})
            print(json.dumps({'dataset':s['dataset'],'stage':stage,'preset':v,'index':i+1}),flush=True)
    if stage=='qa':
        for v in presets:write_jsonl(root/v/'predictions.jsonl',
             [load(root/v/'qa'/filename(i,s))['prediction'] for i,s in enumerate(samples)])


def report(root,presets,official):
    p,samples=inputs(root);names=list(presets)
    if p['phase']=='development':names=['baseline']+names
    result={'dataset':p['dataset'],'phase':p['phase'],'n':len(samples),'arms':{},'paired':{},
             'fixture_only':any(p[k].get('backend')!='local' for k in ['teacher_model','qa_model']),
             'human_factuality':None,'source_hash':source_hash()};scored={}
    for v in names:
        rows,metrics,values=score(root,v,samples,official);scored[v]=(rows,values)
        result['arms'][v]={'metrics':metrics,'qa_success':sum(r['status']=='ok' for r in rows),
           'predictions_hash':digest(rows),'failures':dict(Counter((r.get('failure') or {}).get('type','ok') for r in rows)),
           'mean_calls':sum(r['metrics']['model_calls'] for r in rows)/len(rows),
           'p50_stage_sum':quantile([r['metrics']['total_seconds'] for r in rows],.5),
           'p95_stage_sum':quantile([r['metrics']['total_seconds'] for r in rows],.95)}
    base='baseline' if p['phase']=='development' else 'R0'
    for v in names:
        if v==base:continue
        a,va=scored[base];b,vb=scored[v]
        result['paired'][v]=(compare_freeform(a,b,samples,1000,2056) if va is None else paired_bootstrap(va,vb,10000,2056))
    if base=='baseline' and digest(scored[base][0])!=p['historical_baseline_hash']:raise ValueError('Historical baseline changed')
    save(root/'report.json',result)
    return result


def verify(root,presets,official):
    """每个新实际调用逐字重建；历史基线只校验已验收的预测摘要，不冒称重跑。"""
    from transformers import AutoTokenizer
    p,samples=inputs(root)
    tt=AutoTokenizer.from_pretrained(p['teacher_model']['model'],local_files_only=True)
    qt=AutoTokenizer.from_pretrained(p['qa_model']['model'],local_files_only=True)
    count=0
    for v in presets:
        rows=read_jsonl(root/v/'predictions.jsonl')
        if len(rows)!=len(samples):raise ValueError('Missing predictions')
        for i,(s,pred) in enumerate(zip(samples,rows)):
            prep=load(root/v/'plan'/filename(i,s))['preparation']
            replay=Recorded(prep['generation_trace'],tt,prep['failure'])
            rebuilt=prepare(s,replay,cfg(),v);replay.finished()
            stable_equal(rebuilt,prep,['status','failure','operations','trace','evidence','condition_audit'])
            trace_equal(rebuilt['generation_trace'],prep['generation_trace']);metric_equal(rebuilt['metrics'],prep['metrics'])
            replay=Recorded(pred['generation_trace'],qt,pred['failure'])
            rebuilt=answer(s,prep,replay,cfg(),v);replay.finished()
            stable_equal(rebuilt,pred,['status','failure','answer','initial_messages','common_preparation_hash','method_hash'])
            trace_equal(rebuilt['generation_trace'],pred['generation_trace']);metric_equal(rebuilt['metrics'],pred['metrics']);count+=1
    previous=load(root/'report.json');new=report(root,presets,official)
    if previous!=new:raise ValueError('Report recomputation differs')
    save(root/'verification.json',{'passed':True,'new_predictions_replayed':count,'report_hash':digest(new)})


def select(root):
    """只用旧开发集选R1/R2，并在新确认集首轮推理前登记。"""
    for ds in ARMS:
        dev=root/'development'/ds;fresh=root/'fresh-confirmation'/ds
        if (fresh/'selection.json').exists():raise ValueError('Selection already frozen')
        r=load(dev/'report.json');v=load(dev/'verification.json')
        if not v['passed'] or v['report_hash']!=digest(r):raise ValueError('Verify development before selection')
        key='sacrebleu' if ds=='fetaqa' else 'accuracy'
        candidate=max(['R1','R2'],key=lambda k:r['arms'][k]['metrics'][key])
        save(fresh/'selection.json',{'candidate':candidate,'development_report_hash':digest(r),
             'fresh_samples_hash':load(fresh/'protocol.json')['samples_hash'],'source_hash':source_hash()})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('phase',choices=['freeze','plan','qa','report','verify','select'])
    p.add_argument('--root',type=Path,required=True);p.add_argument('--prior',type=Path)
    p.add_argument('--extensions',type=Path);p.add_argument('--official',type=Path)
    p.add_argument('--presets',nargs='+',choices=PRESETS,default=['R1','R2'])
    args=p.parse_args()
    if args.phase=='freeze':freeze(args)
    elif args.phase in {'plan','qa'}:infer(args.root,args.presets,args.phase)
    elif args.phase=='report':report(args.root,args.presets,args.official)
    elif args.phase=='verify':verify(args.root,args.presets,args.official)
    else:select(args.root)


if __name__=='__main__':main()
