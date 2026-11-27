"""HiTab教师上下文独立开发对照，固定已选择的3B checkpoint-64。

仅新生成原100开发题的教师计划与QA；不训练、不重选QA检查点，不读取
确认或test。新方法的旧摘要契约修复与可逆坐标编码作为一个整体比较。
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import time

from tableqa.clustered import paired_accuracy
from tableqa.data import digest, read_jsonl, write_jsonl
from tableqa.hitab_coordinates import restore
from tableqa.hitab_evaluation import OfficialHiTabScorer
from tableqa.hitab_teacher_context import prepare, answer, identity
from tableqa.hitab_pipeline import prepare as old_prepare
from tableqa.models import make_model, ReplayModel
from scripts.run_accuracy_study import cfg, source_hash
from scripts.run_representation_study import save, load, filename
from scripts.verify_representation_study import Recorded, stable_equal, trace_equal, metric_equal
from scripts.evaluate_hitab_qa import qa_cost


def require(ok,message):
    if not ok:raise ValueError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def adapter_hash(path):
    return digest({name:sha(Path(path)/name) for name in ['adapter_config.json','adapter_model.safetensors']})


def freeze(args):
    """冻结前验证旧S0完整报告、共用源码与新提示实际token长度。"""
    from transformers import AutoTokenizer
    root=args.root;sft=args.baseline
    require(not (root/'protocol.json').exists(),'Preserve teacher context freeze')
    report=load(sft/'evaluation/report.json');verified=load(sft/'evaluation/verification.json')
    require(verified['passed'] is True and verified['report_hash']==digest(report),'S0 report not verified')
    require(load(sft/'evaluation/queue-status.json')['phase']=='development_verified','S0 evaluation not complete')
    selection=report['selected'];design=load(root/'next-study-design.json')
    require(selection['checkpoint']==64 and selection['accuracy']==.47,'Changed selected QA baseline')
    require(digest(report)==design['baseline_sft_report_hash'],'Baseline report differs from design')
    require(adapter_hash(selection['adapter'])==design['qa_adapter_identity'],'Selected QA weights/config changed')
    # 所有旧S0共用文件保持逐字一致，新方法只能来自本轮新增模块。
    current=Path(__file__).resolve().parents[1]
    for name,value in load(sft/'source-training-v1/source-manifest.json').items():
        require(sha(current/name)==value,'Shared S0 source changed: '+name)
    samples=read_jsonl(sft/'evaluation/samples.jsonl');baseline=read_jsonl(sft/'evaluation/checkpoint-64/chain-predictions.jsonl')
    old_preps=read_jsonl(sft/'evaluation/preparations.jsonl')
    require(len(samples)==len(baseline)==len(old_preps)==100,'Incomplete original development')
    require(digest(samples)==design['frozen_development_samples_hash'],'Development samples changed')
    require(digest(baseline)==report['arms']['64-chain']['predictions_hash'],'S0 baseline predictions changed')
    require(all(b['common_preparation_hash']==digest(p) for b,p in zip(baseline,old_preps)),
            'Baseline used other preparations')
    old_root=Path(load(sft/'training-protocol.json')['baseline_root'])
    original=load(old_root/'protocol.json')
    teacher=original['models']['teacher'];qa=dict(original['models']['qa'],adapter=selection['adapter'])
    tokenizer=AutoTokenizer.from_pretrained(teacher['model'],local_files_only=True)
    prompts=read_jsonl(root/'prompts.jsonl');preflight=load(root/'preflight.json')
    require(sha(root/'prompts.jsonl')==design['candidate_prompts_sha256'],'Candidate prompts changed')
    require(digest(identity(cfg()))==digest(design['candidate_method']),'Candidate method changed')
    require([s['id'] for s in samples]==[r['id'] for r in prompts],'Prompt identity/order differs')
    lengths=[]
    for s,export in zip(samples,prompts):
        fixture={'operations':[{'op':'Generate_key_rows_abstract'}]}
        messages=prepare(s,ReplayModel([fixture]),cfg())['generation_trace'][0]['messages']
        require(messages==export['plan_messages'],'Actual first prompt differs from preflight')
        old_messages=old_prepare(s,ReplayModel([fixture]),cfg())['generation_trace'][0]['messages']
        require(restore(json.loads(messages[1]['content']),s['_hitab']['raw_width'])==json.loads(old_messages[1]['content']),
                'Public payload is not exactly reversible')
        lengths.append(len(tokenizer.apply_chat_template(messages,tokenize=True,add_generation_prompt=True)))
    require(lengths==[r['candidate'] for r in preflight['rows']],'Server tokenizer counts differ')
    write_jsonl(root/'samples.jsonl',samples);write_jsonl(root/'baseline.jsonl',baseline)
    write_jsonl(root/'baseline-preparations.jsonl',old_preps)
    protocol={'phase':'development','source_hash':source_hash(),'entry_sha256':sha(__file__),
        'samples_hash':digest(samples),'baseline_hash':digest(baseline),'n':100,
        'baseline_report_hash':digest(report),'baseline_root':str(sft.resolve()),
        'teacher_model':teacher,'qa_model':qa,'qa_adapter_identity':adapter_hash(selection['adapter']),
        'method':identity(cfg()),'teacher_identity':original['model_identity']['teacher'],
        'qa_base_identity':original['model_identity']['qa'],
        'baseline_accuracy':.47,'selection':'fixed S0 checkpoint64; only teacher context changes',
        'test_used':False,'confirmation_used':False,'training':False,
        'initial_input_over_budget':sum(n>3584 for n in lengths),'initial_input_max':max(lengths)}
    OfficialHiTabScorer(old_root/'raw').verify_sources()
    save(root/'protocol.json',protocol)


def inputs(root):
    p=load(root/'protocol.json');samples=read_jsonl(root/'samples.jsonl')
    require(p['source_hash']==source_hash() and p['entry_sha256']==sha(__file__),'Frozen source changed')
    require(p['samples_hash']==digest(samples),'Frozen samples changed')
    require(p['qa_adapter_identity']==adapter_hash(p['qa_model']['adapter']),'Frozen QA adapter changed')
    for role,identity_name in [('teacher','teacher_identity'),('qa','qa_base_identity')]:
        for name,value in p[identity_name]['files'].items():
            stat=(Path(p[role+'_model']['model'])/name).stat()
            require(stat.st_size==value['size'] and stat.st_mtime_ns==value['mtime_ns'],'Base model changed')
    return p,samples


def binding(p,s,stage):
    return digest([p,s,stage])


def infer(root,stage):
    p,samples=inputs(root);pending=[]
    for i,s in enumerate(samples):
        path=root/stage/filename(i,s);key=binding(p,s,stage)
        if path.exists():require(load(path)['binding']==key,'Resume binding changed')
        else:pending.append((i,s,path,key))
    if not pending:return
    model=make_model(p['teacher_model' if stage=='plan' else 'qa_model'])
    warm=model.generate([{'role':'system','content':'Return a JSON object.'},
                         {'role':'user','content':'Return {"ready":true}.'}])
    save(root/f'warmup-{stage}-{time.time_ns()}.json',warm)
    for i,s,path,key in pending:
        if stage=='plan':value=prepare(s,model,cfg())
        else:
            prior=load(root/'plan'/filename(i,s))
            require(prior['binding']==binding(p,s,'plan'),'Plan binding changed')
            value=answer(s,prior['value'],model,cfg())
        save(path,{'binding':key,'value':value})
        save(root/'progress.json',{'stage':stage,'completed':i+1,'n':len(samples)})
        print({'stage':stage,'completed':i+1},flush=True)


def teacher_cost(plans):
    trace=[item for p in plans for item in p['generation_trace']]
    responses=[r['response'] for r in trace if r['response'] is not None]
    budget=sum((r.get('error') or '').startswith('ContextLimitError:') for r in trace)
    return {'request_attempts':len(trace),'generated_responses':len(responses),
        'pre_generation_budget_rejections':budget,
        'other_backend_failures':len(trace)-len(responses)-budget,
        'generated_input_tokens':sum(r['input_tokens'] for r in responses),
        'generated_output_tokens':sum(r['output_tokens'] for r in responses),
        'model_seconds':sum(r['metrics']['model_seconds'] for r in plans)}


def verify(root):
    """新100计划和100QA重放后统一判分；旧47%基线只复用已验收结果。"""
    from transformers import AutoTokenizer
    p,samples=inputs(root);tokens={role:AutoTokenizer.from_pretrained(p[role+'_model']['model'],local_files_only=True)
                                   for role in ['teacher','qa']}
    predictions=[];plans=[]
    for i,s in enumerate(samples):
        item=load(root/'plan'/filename(i,s));require(item['binding']==binding(p,s,'plan'),'Plan binding differs')
        old=item['value'];recorded=Recorded(old['generation_trace'],tokens['teacher'])
        new=prepare(s,recorded,cfg());recorded.finished()
        stable_equal(new,old,['status','operations','operation_chain','failure','errors','evidence','trace','method_hash'])
        trace_equal(new['generation_trace'],old['generation_trace']);metric_equal(new['metrics'],old['metrics'])
        item=load(root/'qa'/filename(i,s));require(item['binding']==binding(p,s,'qa'),'QA binding differs')
        pred=item['value'];recorded=Recorded(pred['generation_trace'],tokens['qa'])
        new=answer(s,old,recorded,cfg());recorded.finished()
        stable_equal(new,pred,['answer','status','failure','failure_stage','upstream_failure','initial_messages','common_preparation_hash','method_hash'])
        trace_equal(new['generation_trace'],pred['generation_trace']);metric_equal(new['metrics'],pred['metrics'])
        plans.append(old);predictions.append(pred)
    baseline=read_jsonl(root/'baseline.jsonl');require(digest(baseline)==p['baseline_hash'],'Baseline changed')
    scorer=OfficialHiTabScorer(Path(load(Path(p['baseline_root'])/'training-protocol.json')['baseline_root'])/'raw')
    scorer.verify_sources()
    a=[scorer.score(row['answer'],s['reference'],status=row['status']) for s,row in zip(samples,baseline)]
    b=[scorer.score(row['answer'],s['reference'],status=row['status']) for s,row in zip(samples,predictions)]
    require(sum(a)/100==p['baseline_accuracy'],'Original baseline score differs')
    report={'phase':'development','n':100,'verified_plans':100,'verified_qa':100,'baseline_accuracy':sum(a)/100,
        'candidate_accuracy':sum(b)/100,'paired':paired_accuracy(samples,a,b,seed=2082),
        'prepared':sum(row['status']=='prepared' for row in plans),
        'plan_failures':dict(Counter((row.get('failure') or {}).get('type','ok') for row in plans)),
        'qa_statuses':dict(Counter(row['status'] for row in predictions)),
        'new_teacher_cost':teacher_cost(plans),'new_qa_cost':qa_cost(predictions),
        'baseline_predictions_hash':digest(baseline),'candidate_predictions_hash':digest(predictions),
        'qa_weights_fixed':True,'test_used':False,'confirmation_used':False,
        'effect_scope':'combined contract correction and reversible context encoding; no separate accuracy attribution'}
    scorer.verify_sources();write_jsonl(root/'predictions.jsonl',predictions)
    save(root/'report.json',report);save(root/'verification.json',{'passed':True,'source_hash':source_hash(),'report_hash':digest(report)})
    print(report,flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('stage',choices=['freeze','plan','qa','verify'])
    p.add_argument('--root',type=Path,required=True);p.add_argument('--baseline',type=Path)
    args=p.parse_args()
    if args.stage=='freeze':freeze(args)
    elif args.stage=='verify':verify(args.root)
    else:infer(args.root,args.stage)


if __name__=='__main__':main()
