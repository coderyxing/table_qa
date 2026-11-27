"""固定200来源的原表上下文QA对照；显式区分训练诊断与原开发验证。

每条记录绑定原计划与原QA。失败继续计入，模型按数据集加载原适配器。
真实生成与CPU回放分阶段执行，禁止覆盖已有预测或把合成测试当成绩。
"""
import argparse
from collections import Counter
import gc
from pathlib import Path
import subprocess
import sys

from tableqa.data import digest, read_jsonl, write_jsonl
from tableqa.evidence_context import answer, identity
from scripts.run_accuracy_study import cfg
from scripts.run_fixed_context_qa import load, save, sha, require


def cohort_split(method):
    """两个登记范围分别冻结，不把未知方法或旧确认数据当开发集。"""
    scopes={'fixed-plan-full-source-context-train-pilot-v1':'train',
            'fixed-plan-full-source-context-original-development-v1':'validation'}
    require(method in scopes,'Unknown source-context cohort')
    return scopes[method]


def inputs(root):
    """冻结所有源文件、样本与原记录；不接受只挑正确/可执行题的子集。"""
    p=load(root/'proposal.json');body=dict(p);expected=body.pop('proposal_hash')
    require(digest(body)==expected and p['candidate']==identity(cfg()),'Proposal differs')
    manifest=load(root/'source/source-manifest.json');source=Path(__file__).resolve().parents[1]
    require(digest(manifest)==p['source_manifest_hash'],'Source identity differs')
    for name,h in manifest.items():require(sha(source/name)==h,'Executed source differs: '+name)
    for name,h in p['files'].items():require(sha(root/name)==h,'Frozen inputs differ: '+name)
    samples=load(root/'samples.json');records=load(root/'baseline-records.json')
    require(len(samples)==len(records)==200 and Counter(s['dataset'] for s in samples)=={'wikitq':100,'tabfact':100},'Exact200 required')
    require(all(s['split']==cohort_split(p['method']) for s in samples),'Frozen cohort split differs')
    require(len({(s['dataset'],s['id']) for s in samples})==200,'Duplicate sources')
    for s,r in zip(samples,records):
        require(r['sample_hash']==digest(s) and r['prediction']['common_preparation_hash']==digest(r['preparation']), 'Baseline binding differs')
    require(p['max_new_qa_attempts']==sum(2-r['preparation']['metrics']['repairs'] for r in records
            if r['preparation']['status']=='prepared'),'Frozen call budget differs')
    return p,samples,records


def run(root):
    from tableqa.models import make_model
    from scripts.run_component_train_pilot import TokenAuditedModel
    p,samples,records=inputs(root);approval=load(root/'authorization.json')
    require(approval['approved'] is True and approval['proposal_hash']==p['proposal_hash'],'Scope not registered')
    require(not (root/'results').exists(),'Never restart existing results')
    require(not subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'],text=True).strip(),'GPU occupied')
    base=Path(next(iter(p['qa_models'].values()))['model'])
    for name,h in p['base_files'].items():require(sha(base/name)==h,'Base model differs')
    for ds,config in p['qa_models'].items():
        require(digest({n:sha(Path(config['adapter'])/n) for n in ['adapter_config.json','adapter_model.safetensors']})==p['adapter_hashes'][ds],'Adapter differs')
    (root/'results').mkdir()
    for ds,config in p['qa_models'].items():
        model=TokenAuditedModel(make_model(config))
        for i,(sample,record) in enumerate(zip(samples,records)):
            if sample['dataset']!=ds:continue
            pred=answer(sample,record['preparation'],model,cfg())
            require(len(pred['generation_trace'])<=2-record['preparation']['metrics']['repairs'],'Shared repair exceeded')
            save(root/'results'/f'{i:03d}.json',{'sample_hash':digest(sample),'preparation_hash':digest(record['preparation']),'prediction':pred})
            save(root/'queue-status.json',{'phase':'fixed_plan_qa','completed':i+1,'n':200,'dataset':ds})
        del model;gc.collect()
        import torch
        torch.cuda.empty_cache()


def verify(root, official):
    """逐token/解码/消息/执行重放后弱筛；不把新QA正确当成原链语义通过。"""
    from transformers import AutoTokenizer
    from tableqa.models import first_object_end
    from tableqa.clustered import paired_accuracy
    from tableqa.evaluation import diagnostic_score
    from scripts.verify_representation_study import Recorded,stable_equal,trace_equal,metric_equal
    p,samples,records=inputs(root)
    tok=AutoTokenizer.from_pretrained(next(iter(p['qa_models'].values()))['model'],local_files_only=True)
    base=Path(next(iter(p['qa_models'].values()))['model'])
    for name in ['tokenizer.json','tokenizer_config.json','vocab.json','merges.txt']:
        require(sha(base/name)==p['base_files'][name],'Tokenizer differs')
    require({f.name for f in (root/'results').glob('*.json')}=={f'{i:03d}.json' for i in range(200)},'Exact result coverage required')
    predictions=[];calls=0
    for i,(s,r) in enumerate(zip(samples,records)):
        value=load(root/'results'/f'{i:03d}.json');pred=value['prediction'];plan=r['preparation']
        require(value['sample_hash']==digest(s) and value['preparation_hash']==digest(plan),'Result binding differs')
        for entry in pred['generation_trace']:
            response=entry['response']
            if response is None:continue
            ids=tok.apply_chat_template(entry['messages'],tokenize=True,add_generation_prompt=True)
            output=response['output_token_ids'];text=tok.decode(output,skip_special_tokens=True);end=first_object_end(text)
            require(ids==response['input_token_ids'] and len(ids)<=3584,'Input encoding differs')
            require(0<len(output)<=512 and response['output_tokens']==len(output) and response['raw_text']==text and response['text']==(text[:end] if end is not None else text),'Output decoding differs')
        replay=Recorded(pred['generation_trace'],tok);actual=answer(s,plan,replay,cfg());replay.finished()
        stable_equal(actual,pred,['status','answer','failure','failure_stage','initial_messages','method_hash','common_preparation_hash'])
        trace_equal(actual['generation_trace'],pred['generation_trace']);metric_equal(actual['metrics'],pred['metrics'])
        require(len(pred['generation_trace'])<=2-plan['metrics']['repairs'],'Shared repair differs')
        calls+=len(pred['generation_trace']);predictions.append(pred)
    require(calls<=p['max_new_qa_attempts'],'Frozen total call budget exceeded')
    output=root/'statistics';require(not output.exists(),'Preserve prior statistics');output.mkdir()
    groups={}
    for ds in ['wikitq','tabfact']:
        indexes=[i for i,s in enumerate(samples) if s['dataset']==ds]
        chosen=[samples[i] for i in indexes];new=[predictions[i] for i in indexes]
        old=[records[i]['prediction'] for i in indexes]
        if ds=='wikitq':
            scores=[]
            for name,rows in [('baseline',old),('candidate',new)]:
                folder=output/name;folder.mkdir();write_jsonl(folder/'samples.jsonl',chosen);write_jsonl(folder/'predictions.jsonl',rows)
                command=[sys.executable,'-X','utf8','-B','-m','scripts.evaluate_wtq_official',str(folder/'samples.jsonl'),str(folder/'predictions.jsonl'),str(folder/'official'),'--evaluator',str(official/'evaluator.py'),'--tagged',str(official/'tagged/data')]
                result=subprocess.run(command,cwd=Path(__file__).resolve().parents[1],capture_output=True,text=True,encoding='utf-8')
                (folder/'official.log').write_text(result.stdout+result.stderr,encoding='utf-8');require(result.returncode==0,'Official scoring failed')
                scored=load(folder/'official/scores.json')['scores'];require([r['id'] for r in scored]==[s['id'] for s in chosen],'Official order differs')
                scores.append([r['score'] for r in scored])
            a,b=scores
        else:
            a=[diagnostic_score(v,s) for v,s in zip(old,chosen)];b=[diagnostic_score(v,s) for v,s in zip(new,chosen)]
        groups[ds]=paired_accuracy(chosen,a,b)
    save(root/'verification.json',{'records_replayed':200,'new_qa_attempts':calls,'new_teacher_calls':0,'groups':groups,
         'scope':('train diagnostic, not independent generalization' if cohort_split(p['method'])=='train'
                  else 'original development only; not independent confirmation/test'),
         'semantic_training_approval':False,'default_changed':False,'proposal_hash':p['proposal_hash']})


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('stage',choices=['run','verify'])
    parser.add_argument('--root',type=Path,required=True);parser.add_argument('--official',type=Path)
    args=parser.parse_args()
    if args.stage=='run':run(args.root.resolve())
    else:
        require(args.official is not None,'Pinned WikiTQ source required')
        verify(args.root.resolve(),args.official.resolve())
