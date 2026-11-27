"""4096官方答案规模对照：沿用512题冻结库，只训练／评价原开发集。

不修改旧产物，不重用已看过的确认集调参。规模是唯一训练变化；检查点先按
原表QA原开发主指标选择，再接回同一教师计划评价，不重新生成教师链。
完整CPU验收同时检查曝光、有限权重、真实消息及官方／标准分数。
"""
import argparse
import gc
import hashlib
import importlib.util
from pathlib import Path
import shutil
import sys

from tableqa.data import digest,read_jsonl,write_jsonl,table_fingerprint
from tableqa.models import make_model
from tableqa.evaluation import paired_bootstrap
from tableqa.reporting import compare_freeform
from scripts.run_accuracy_study import source_hash
from scripts.run_representation_study import load,save


def require(ok,message):
    """冻结和验收检查不能被python -O关闭。"""
    if not ok:raise ValueError(message)


def file_hash(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def module(path,name,expected=None):
    """动态加载原冻结入口，绑定真实字节，避免当前工作树改变旧行为。"""
    if expected:require(file_hash(path)==expected,'Frozen entry changed: '+str(path))
    spec=importlib.util.spec_from_file_location(name,path);obj=importlib.util.module_from_spec(spec)
    sys.modules[name]=obj;spec.loader.exec_module(obj);return obj


def helpers(args):
    """三个助手来自已经验收的512题试验，各自SHA在新协议中冻结。"""
    return (module(args.base/'entry/train_accuracy_qa.py','_scale_train'),
            module(args.base/'entry/verify_accuracy_qa_goal.py','_scale_verify'),
            module(args.repair/'pipeline-qa-sft/entry/evaluate_accuracy_qa_pipeline.py','_scale_pipeline'))


def validate_pool(pool,ds,previous):
    """保留原512样本和目标前缀；扩量不能悄悄换题、换参考或掺入教师链。"""
    p=load(pool/ds/'protocol.json');sources=read_jsonl(pool/ds/'source-samples.jsonl');rows=read_jsonl(pool/ds/'records.jsonl')
    require(p['n']==len(sources)==len(rows)==4096,'Expected 4096 pool sources')
    require(p['sources_hash']==digest(sources) and p['records_hash']==digest(rows),'Pool bytes changed')
    require(sources[:512]==read_jsonl(previous/ds/'source-samples.jsonl'),'512 source prefix changed')
    require(rows[:512]==read_jsonl(previous/ds/'records.jsonl'),'512 target prefix changed')
    require(len({s['id'] for s in sources})==4096,'Duplicate training source IDs')
    require(all(s['dataset']==ds and s['split']=='train' for s in sources),'Non-train pool source')
    require(all(row.get('teacher_chain_supervision') is False for row in rows),'Unreviewed chain target')
    return p,sources,rows


def freeze(args):
    """查看新模型成绩前冻结规模试验；门槛只读取原开发结果。"""
    from transformers import AutoTokenizer
    from tableqa.training import prepare_training_data
    train,verify,pipeline=helpers(args)
    require(load(args.base/'workflow-status.json')['state']=='official_qa_complete','512 run incomplete')
    verified=load(args.base/'verification-status.json');require(verified['state']=='verified','512 verification incomplete')
    require(load(Path(verified['report']))['passed'],'512 report not passed')
    pool_report=load(args.pool/'cpu-verification.json');require(pool_report['passed'],'Pool verification failed')
    for ds in ['wikitq','tabfact','fetaqa']:
        root=args.root/ds;require(not (root/'protocol.json').exists(),'Preserve existing scale protocol')
        old=train.check(args.base/ds);pp,sources,rows=validate_pool(args.pool,ds,args.base)
        compare=load(args.base/ds/'development-comparison.json');key='sacrebleu' if ds=='fetaqa' else 'accuracy'
        require(compare['selected'][key]>compare['base'][key],'No original-dev benefit; do not expand '+ds)
        tokenizer=AutoTokenizer.from_pretrained(old['qa_model']['model'],local_files_only=True)
        config=load(args.base/ds/'train-config.json');_,budget=prepare_training_data(config,rows,tokenizer)
        samples=read_jsonl(args.repair/'development'/ds/'samples.jsonl')
        p=dict(old,method='official-qa-scale-4096-v1',n=4096,records_hash=digest(rows),
            source_samples_hash=digest(sources),distinct_tables=len({s['table_id'] for s in sources}),
            evaluation_hashes={'development':digest(samples)},training_complete=False,
            evaluation_scope='original development only; no fresh/test evaluation',
            selection='verified nested official pool seed2058; unchanged original512 prefix',
            base_root=str(args.base),pool_root=str(args.pool),
            orchestrator_sha256=file_hash(Path(__file__)),pool_protocol_hash=digest(pp),pool_verification_hash=digest(pool_report),
            training_config_hash=digest(config),source_hash=source_hash(),
            reused_baseline_predictions_hash=digest(read_jsonl(args.base/ds/'development/base/predictions.jsonl')),
            helper_hashes={name:file_hash(path) for name,path in {
                'train':args.base/'entry/train_accuracy_qa.py','verify':args.base/'entry/verify_accuracy_qa_goal.py',
                'pipeline':args.repair/'pipeline-qa-sft/entry/evaluate_accuracy_qa_pipeline.py'}.items()},
            scale_gate='positive original-development main metric only',confirmation_not_used_for_scale_gate=True)
        save(root/'protocol.json',p);save(root/'train-config.json',config);save(root/'training-budget.json',budget)
        write_jsonl(root/'source-samples.jsonl',sources);write_jsonl(root/'records.jsonl',rows)
        write_jsonl(root/'development/samples.jsonl',samples)
        # 复用已经逐字验收的相同未适配模型基线；协议明确记录，不冒称重跑。
        shutil.copytree(args.base/ds/'development/base',root/'development/base')
        print('FROZEN',ds,len(rows),flush=True)


def checked(args,ds,train):
    """校验新编排器、三个旧助手、原基线及训练配置，保护断点续跑。"""
    root=args.root/ds;p=train.check(root)
    require(p['orchestrator_sha256']==file_hash(Path(__file__)),'Scale orchestrator changed')
    paths={'train':args.base/'entry/train_accuracy_qa.py','verify':args.base/'entry/verify_accuracy_qa_goal.py',
           'pipeline':args.repair/'pipeline-qa-sft/entry/evaluate_accuracy_qa_pipeline.py'}
    require(p['helper_hashes']=={name:file_hash(path) for name,path in paths.items()},'Scale helper changed')
    require(p['reused_baseline_predictions_hash']==digest(read_jsonl(root/'development/base/predictions.jsonl')),'Baseline changed')
    return p


def run(args):
    """2 epoch／seed42与512题一致；选择只依据原开发原表QA。"""
    from transformers import AutoTokenizer
    import torch
    train,verify,pipeline=helpers(args);require(__debug__,'Verification needs Python without -O')
    excluded_ids=set();excluded_fp=set()
    for phase,base in [('development',args.repair),('fresh-confirmation',args.repair),('confirmation',args.prior)]:
        for ds in ['wikitq','tabfact','fetaqa']:
            for s in read_jsonl(base/phase/ds/'samples.jsonl'):
                excluded_ids.add(s['table_id']);excluded_fp.add(table_fingerprint(s['table']))
    reports={}
    for ds in ['wikitq','tabfact','fetaqa']:
        root=args.root/ds;p=checked(args,ds,train);model_dir=root/'model'
        if not (model_dir/'training-summary.json').exists():
            require(not model_dir.exists(),'Inspect incomplete scale training; do not overwrite')
            result=train.train(load(root/'train-config.json'),read_jsonl(root/'records.jsonl'),model_dir)
            save(model_dir/'training-summary.json',result);gc.collect()
            torch.cuda.empty_cache()
        tokenizer=AutoTokenizer.from_pretrained(p['qa_model']['model'],local_files_only=True)
        training=verify.verify_training(root,p,tokenizer,train,excluded_ids,excluded_fp)
        before,bm,bv=train.evaluate(root,'development','base',None,args.official)
        evaluated=[]
        for path in sorted(model_dir.glob('checkpoint-*'),key=lambda q:int(q.name.split('-')[-1])):
            rows,metrics,values=train.evaluate(root,'development',path.name,str(path),args.official)
            evaluated.append((path,rows,metrics,values))
        key='sacrebleu' if ds=='fetaqa' else 'accuracy';chosen=max(evaluated,key=lambda item:item[2][key])
        selection={'adapter':str(chosen[0]),'development_metrics':chosen[2],'selection_set':'original development only',
            'candidate_checkpoints':[str(item[0]) for item in evaluated],'rule':'max primary; ties earlier epoch',
            'fresh_used_for_selection':False,'records_hash':p['records_hash']}
        save(root/'checkpoint-selection.json',selection);samples=read_jsonl(root/'development/samples.jsonl')
        paired=compare_freeform(before,chosen[1],samples,1000,2061) if ds=='fetaqa' else paired_bootstrap(bv,chosen[3],10000,2061)
        # 通过独立CPU重放再公布开发对照；复制基线也按实际消息重放。
        for name,adapter in [('base',None)]+[(path.name,str(path)) for path,_,_,_ in evaluated]:
            verify.verify_eval(root,'development',name,adapter,tokenizer,train,args.official,root/'cpu-verification')
        own={'base':bm,'selected':chosen[2],'paired':paired,'training':training,'passed':True,
             'human_factuality':None,'formal_test':False,'evaluation_scope':'development only'}
        save(root/'development-comparison.json',own)
        # 原表QA选定权重后固定回接；不按操作链成绩重选epoch。
        candidate=load(args.repair/'fresh-confirmation'/ds/'selection.json')['candidate']
        samples,preps=pipeline.preparations(args.repair,'development',ds,candidate)
        pr=args.root/'pipeline'/ds;write_jsonl(pr/'development/samples.jsonl',samples)
        identity={'scale_protocol_hash':digest(p),'selection_hash':digest(selection),'adapter_hash':train.adapter_hash(str(chosen[0])),
            'teacher_candidate':candidate,'preparations_hash':digest(preps),'qa_preset':'R2','evaluation_scope':'development only'}
        if (pr/'protocol.json').exists():require(load(pr/'protocol.json')==identity,'Scale pipeline protocol changed')
        else:save(pr/'protocol.json',identity)
        for name in ['base','selected']:
            model_config=dict(p['qa_model'])
            if name=='selected':model_config['adapter']=str(chosen[0])
            model=make_model(model_config)
            save(pr/name/'warmup.json',model.generate([{'role':'system','content':'Return JSON.'},{'role':'user','content':'Return {"ready":true}.'}]))
            pipeline.evaluate_group(pr,'development',name,samples,preps,model,identity)
            del model;gc.collect();torch.cuda.empty_cache()
        pipe=pipeline.report_and_verify(pr,'development',samples,preps,tokenizer,identity,args.official)
        reports[ds]={'raw_qa':own,'fixed_teacher_qa':pipe}
        save(args.root/'progress.json',{'dataset':ds,'state':'development_verified'})
    save(args.root/'report.json',{'passed':True,'datasets':reports,'fresh_evaluated':False,'test_evaluated':False})


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('phase',choices=['freeze','run'])
    for name in ['root','pool','base','repair','prior','official']:p.add_argument('--'+name,type=Path,required=True)
    args=p.parse_args()
    try:
        if args.phase=='freeze':freeze(args)
        else:run(args)
    except Exception as exc:
        save(args.root/'failure.json',{'error':repr(exc),'phase':args.phase});raise


if __name__=='__main__':main()
