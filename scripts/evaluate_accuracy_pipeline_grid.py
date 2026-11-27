"""完整原开发管线选择：两个已验收epoch × R1/R2教师计划。

目标是最终管线指标；原表QA的检查点选择保留为独立容量诊断。每个格子
完整生成、重放和判分，不读旧确认成绩、不按题择优、不修改训练产物。
"""
import argparse
import gc
import hashlib
import importlib.util
from pathlib import Path
import sys
import time

from tableqa.accuracy_repair import answer
from tableqa.data import digest,read_jsonl,write_jsonl
from tableqa.models import make_model
from scripts.run_accuracy_study import cfg,score,source_hash
from scripts.run_representation_study import load,save,filename
from scripts.verify_representation_study import Recorded,stable_equal,trace_equal,metric_equal

HELPER_SHA='93fa7af59909d49b4134180229a35030caa9986555583df902a087cdc0873e85'


def require(ok,message):
    if not ok:raise ValueError(message)


def file_hash(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def select_pipeline(candidates,key,preferred):
    """整集选型，分数并列依次选较少训练量、较早epoch和原教师。"""
    require(bool(candidates),'Empty pipeline grid')
    import math
    for c in candidates:
        require(isinstance(c['metrics'][key],(int,float)) and math.isfinite(c['metrics'][key]),'Invalid main metric')
    return min(candidates,key=lambda c:(-c['metrics'][key],c['training_sources'],c['epoch'],c['teacher']!=preferred,c['teacher']))


def helper(path):
    """共用等待和来源验收助手的已测试冻结版本，不改旧控制器。"""
    require(file_hash(path)==HELPER_SHA,'Frozen factor helper changed')
    spec=importlib.util.spec_from_file_location('_grid_factor_helper',path)
    obj=importlib.util.module_from_spec(spec);sys.modules[spec.name]=obj;spec.loader.exec_module(obj);return obj


def checkpoint_proofs(report,ds):
    """接受两种真实验收结构，必须包含该数据集全部epoch的权重身份。"""
    item=report['datasets'][ds]
    return (item['training'] if 'training' in item else item['raw_qa']['training'])['weights']


def run(args,common):
    from transformers import AutoTokenizer
    import torch
    require(__debug__,'Exact replay needs Python without -O')
    verified=common.verified_model_report(args.b0)
    train_path=args.library/'entry/train_accuracy_qa.py'
    pipeline_path=args.repair/'pipeline-qa-sft/entry/evaluate_accuracy_qa_pipeline.py'
    train=common.module(train_path,'_grid_train');pipeline=common.module(pipeline_path,'_grid_pipeline')
    reports={}
    for ds in ['wikitq','tabfact','fetaqa']:
        root=args.root/ds;trained=train.check(args.b0/ds);proofs=checkpoint_proofs(verified,ds)
        checkpoints=sorted(proofs,key=lambda name:int(Path(name).name.split('-')[-1]))
        require(len(checkpoints)==2,'Require complete two-epoch grid')
        for path in checkpoints:require(train.adapter_hash(path)==proofs[path]['identity'],'Verified weights changed')
        preferred=load(args.repair/'fresh-confirmation'/ds/'selection.json')['candidate']
        factors={name:pipeline.preparations(args.repair,'development',ds,name) for name in ['R1','R2']}
        samples=factors['R1'][0];require(samples==factors['R2'][0],'Grid questions differ')
        protocol={'method':'final-pipeline-development-grid-v1','dataset':ds,'source_hash':source_hash(),
            'entry_sha256':file_hash(Path(__file__)),'helper_sha256':HELPER_SHA,
            'library_hashes':{'train':file_hash(train_path),'pipeline':file_hash(pipeline_path)},
            'training_sources':trained['n'],'training_protocol_hash':digest(trained),'verification_hash':digest(verified),
            'weights':proofs,'samples_hash':digest(samples),'preparations_hashes':{name:digest(v[1]) for name,v in factors.items()},
            'qa_model':trained['qa_model'],'qa_preset':'R2','preferred_teacher':preferred,
            'selection':'max original-dev final-pipeline primary; ties fewer sources, earlier epoch, prior teacher',
            'confirmation_used':False,'test_used':False}
        if (root/'protocol.json').exists():require(load(root/'protocol.json')==protocol,'Pipeline grid protocol changed')
        else:save(root/'protocol.json',protocol)
        candidates=[];replayed=0
        tokenizer=AutoTokenizer.from_pretrained(trained['qa_model']['model'],local_files_only=True)
        for epoch,path in enumerate(checkpoints,1):
            p=dict(protocol,active_epoch=epoch,active_adapter=path,active_adapter_hash=train.adapter_hash(path))
            model=make_model(dict(trained['qa_model'],adapter=path))
            save(root/Path(path).name/f'warmup-{time.time_ns()}.json',model.generate([
                {'role':'system','content':'Return JSON.'},{'role':'user','content':'Return {"ready":true}.'}]))
            for teacher,(_,preps) in factors.items():
                folder=root/Path(path).name/teacher;write_jsonl(folder/'development/samples.jsonl',samples)
                pipeline.evaluate_group(folder,'development','selected',samples,preps,model,p)
            del model;gc.collect();torch.cuda.empty_cache()
            for teacher,(_,preps) in factors.items():
                folder=root/Path(path).name/teacher/'development';rows=read_jsonl(folder/'selected/predictions.jsonl')
                require([(r['dataset'],r['id']) for r in rows]==[(s['dataset'],s['id']) for s in samples],'Incomplete grid predictions')
                for i,(s,prep,pred) in enumerate(zip(samples,preps,rows)):
                    case=load(folder/'selected/cases'/filename(i,s))
                    require(case['binding']==pipeline.case_binding(p,'development',s,prep,'selected') and case['prediction']==pred,
                            'Grid case binding differs')
                    replay=Recorded(pred['generation_trace'],tokenizer,pred['failure'])
                    rebuilt=answer(s,prep,replay,cfg(),'R2');replay.finished()
                    stable_equal(rebuilt,pred,['status','failure','answer','initial_messages','common_preparation_hash','method_hash'])
                    trace_equal(rebuilt['generation_trace'],pred['generation_trace']);metric_equal(rebuilt['metrics'],pred['metrics']);replayed+=1
                _,metrics,_=score(folder,'selected',samples,args.official)
                candidates.append({'training_sources':trained['n'],'epoch':epoch,'teacher':teacher,
                    'adapter':path,'adapter_hash':p['active_adapter_hash'],'metrics':metrics,'n':len(samples),
                    'predictions_hash':digest(rows),'passed':True})
            require(train.adapter_hash(path)==p['active_adapter_hash'],'Grid weights changed during inference')
        key='sacrebleu' if ds=='fetaqa' else 'accuracy'
        reports[ds]={'candidates':candidates,'development_choice':select_pipeline(candidates,key,preferred),
            'predictions_replayed':replayed,'expected_candidates':4,'passed':True,'scope':'original development only',
            'selection_bias':'same development used for selection; not independent generalization evidence',
            'human_factuality':None,'formal_test':False,'confirmation_evaluated':False,'per_question_routing':False}
        save(root/'report.json',reports[ds]);print(ds,reports[ds],flush=True)
    save(args.root/'report.json',{'passed':True,'datasets':reports,'scope':'original development only'})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['root','b0','library','repair','official']:p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--wait-scale',action='store_true');args=p.parse_args()
    common=helper(Path(__file__).with_name('evaluate_accuracy_plan_factors.py'))
    try:
        if args.wait_scale:common.wait_for_scale(args)
        save(args.root/'queue-status.json',{'state':'evaluating_pipeline_grid','time':time.time()})
        run(args,common)
        save(args.root/'queue-status.json',{'state':'pipeline_grid_verified','time':time.time()})
    except Exception as exc:
        save(args.root/'failure.json',{'error':repr(exc)})
        save(args.root/'queue-status.json',{'state':'failed','error':repr(exc),'time':time.time()});raise


if __name__=='__main__':main()
