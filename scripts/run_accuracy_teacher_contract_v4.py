"""教师参数语义第四版：完整保留R2规则再叠加R4：固定已选QA，只改变原开发集的计划提示。

覆盖全局计数与分组计数、比较总体、自由文本证据保留。四类协议和执行器
不变，条件检查仅告警；不增加修复或摘要，不读取确认／test进行选择。
"""
import argparse
from dataclasses import asdict
import gc
import hashlib
import json
from pathlib import Path
import time

from tableqa.accuracy import semantic_warnings,repair_feedback
from tableqa.accuracy_repair import transform_plan,answer,PLAN_RULES,spec as qa_spec
from tableqa.core import TableState
from tableqa.data import digest,read_jsonl,write_jsonl
from tableqa.evaluation import paired_bootstrap
from tableqa.inference import public,context,system_prompt
from tableqa.models import make_model
from tableqa.operation_language import FOUR_TYPES
from tableqa.reporting import compare_freeform
from tableqa.row_abstracts import predict_row_qa
from scripts.run_accuracy_study import cfg,source_hash,score
from scripts.run_representation_study import load,save,filename
from scripts.verify_representation_study import Recorded,stable_equal,trace_equal,metric_equal

METHOD='teacher-contract-v4'
GLOBAL_COUNT_OPS=[{'op':'Groupby_or_sortby_column','mode':'groupby','by':[],
    'aggregations':[{'fn':'count','as':'total'}]},{'op':'Generate_key_rows_abstract'}]
GENERAL='''
Prepare evidence for the actual question; do not perform a ritual of four steps.
Bind every condition to its column, including negation, time, units and comparison direction.
The title may already identify the subject; never search its name in an unrelated column.
Successive filters are AND. Alternatives on the same column need one in/not_in list.
For cross-column OR or an unsupported negation, retain evidence for QA, not an invented operator.
Keep every column needed later. Grouping destroys other columns; preserve required keys and facts.
Use extreme for all tied minima/maxima. Do not mistake current row order for a ranking.
Dates, units, ranges, scores, notes and ranks such as T1 are not plain numbers. Retain text when
numeric parsing is unjustified. Exclude invalid numeric entries only if the question warrants it.
Generate_key_rows_abstract only hands retained evidence to QA. No generated descriptions or answers.
'''
TASK_RULES={
 'short':'''A global total/count/mean uses by=[]; group by a category only for a per-category request.
count with no column counts records, including missing values. Count after the requested filters.
To count distinct categories, first group those categories, then count the resulting groups.
Do not count one group and present it as the whole-table total.
''',
 'verification':'''Keep the comparison population and possible counterexamples. Filtering to one entity
cannot establish that it is largest, unique, the only one, or greater than all others.
Resolve all/none/only/exactly and every clause, not merely existence of a matching row.
Global count uses by=[]; grouped counts answer per-category counts. Retain all necessary groups
when totals or proportions are compared. Never encode a label or assertion in the final operation.
''',
 'freeform':'''Preserve the facts needed for a complete narrative: names, dates, units, notes and relations.
Keep descriptive columns; do not delete them merely to shorten an already affordable table.
Filter rows only when their exclusion is clearly warranted by the question, preserving every requested entity.
Do not aggregate unless a statistic is explicitly requested. If no necessary transformation is justified,
Generate_key_rows_abstract alone is a valid plan. More operations do not make a plan better.
'''}


def file_hash(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def require(ok,message):
    if not ok:raise ValueError(message)


def adapter_hash(path):
    """同一路径不等于同一权重；每阶段开始前重新核对实际字节。"""
    root=Path(path)
    return digest({p.name:file_hash(p) for p in [root/'adapter_config.json',root/'adapter_model.safetensors']})


def rules(task):
    """示例仅为合成全局计数；自由文本任务不展示容易诱导多余聚合的例子。"""
    text=GENERAL+TASK_RULES[task]
    if task!='freeform':
        text+='Synthetic table: Name=[A,A,B]. Question: How many records are listed? Plan:\n'
        text+=json.dumps({'operations':GLOBAL_COUNT_OPS},ensure_ascii=False)
    return text


def transform(sample,messages):
    """保持R1/R2已有保真数组；变化只在系统级任务规则，原表不裁剪。"""
    result=transform_plan(sample,messages,'R2');result[0]['content']+='\n'+rules(sample['task'])
    return result


def prepare(sample,model,settings):
    """保留原一次全题修复和条件告警，不新增语义硬拦截。"""
    p=predict_row_qa(sample,model,settings,preparation_only=True,prompt_transform=transform,feedback_builder=repair_feedback)
    p['condition_audit']=semantic_warnings(sample,p);return p


def qa_answer(sample,preparation,model,settings):
    """QA逐字沿用R2；方法身份明确区分新的教师规则，避免误标成R2教师。"""
    value=answer(sample,preparation,model,settings,'R2')
    value['qa_method_hash']=value.pop('method_hash');value['qa_preset']=value.pop('preset')
    value.update(method=METHOD,teacher_variant='R4',method_hash=digest({
        'method':METHOD,'teacher_rules': [PLAN_RULES,rules(sample['task'])],'qa_spec':qa_spec('R2',settings)}))
    return value


def initial_messages(sample,settings):
    """与真实首轮逐字相同的CPU预算预检；不使用参考答案。"""
    x=public(sample);state=TableState.from_table(x['table'])
    messages=[{'role':'system','content':system_prompt(settings.mode,settings.typed_quantities,
        settings.semantic_extract,settings.tool_demonstrations,FOUR_TYPES)},
        {'role':'user','content':context(x,state,[],settings.mode,settings.compact,settings.evidence,
        settings.max_block,readable_evidence=settings.readable_evidence,operation_protocol=FOUR_TYPES)}]
    return transform(x,messages)


def freeze(args):
    """QA选择只取完整原开发网格；记录对照预测，不修改任何旧选择文件。"""
    from transformers import AutoTokenizer
    grids={n:load(args.runs/f'pipeline-grid-{n}-20261115/report.json') for n in [512,4096]}
    require(all(v['passed'] for v in grids.values()),'Incomplete pipeline grid')
    for ds in ['wikitq','tabfact','fetaqa']:
        root=args.root/ds;require(not (root/'protocol.json').exists(),'Preserve frozen teacher contract')
        candidates=[]
        for n,g in grids.items():
            rows=g['datasets'][ds]['candidates']
            require(len(rows)==4 and {(r['epoch'],r['teacher']) for r in rows}=={(1,'R1'),(1,'R2'),(2,'R1'),(2,'R2')},'Incomplete checkpoint/teacher grid')
            candidates+=rows
        key='sacrebleu' if ds=='fetaqa' else 'accuracy'
        preferred=load(args.repair/'fresh-confirmation'/ds/'selection.json')['candidate']
        chosen=min(candidates,key=lambda c:(-c['metrics'][key],c['training_sources'],c['epoch'],c['teacher']!=preferred))
        n=chosen['training_sources'];grid=args.runs/f'pipeline-grid-{n}-20261115'/ds
        folder=grid/Path(chosen['adapter']).name/chosen['teacher']/'development'
        samples=read_jsonl(args.repair/'development'/ds/'samples.jsonl')
        require(samples==read_jsonl(folder/'samples.jsonl'),'Different development questions')
        baseline=read_jsonl(folder/'selected/predictions.jsonl');require(digest(baseline)==chosen['predictions_hash'],'Baseline predictions changed')
        protocol=load(grid/'protocol.json');teacher=load(args.repair/'development'/ds/'protocol.json')['teacher_model']
        qa=dict(protocol['qa_model'],adapter=chosen['adapter'])
        # 适配器的两个实际文件摘要，与网格中的已验收身份保持一致。
        identity=adapter_hash(chosen['adapter'])
        require(identity==chosen['adapter_hash'],'QA weights changed')
        tok=AutoTokenizer.from_pretrained(teacher['model'],local_files_only=True)
        budget=[{'id':s['id'],'input_tokens':len(tok.apply_chat_template(initial_messages(s,cfg()),tokenize=True,add_generation_prompt=True))} for s in samples]
        p={'method':METHOD,'dataset':ds,'phase':'development','n':len(samples),'samples_hash':digest(samples),
           'source_hash':source_hash(),'entry_sha256':file_hash(Path(__file__)),'teacher_model':teacher,'qa_model':qa,
           'qa_adapter_hash':identity,'qa_spec':qa_spec('R2',cfg()),'plan_rules_hash':digest([PLAN_RULES,rules(samples[0]['task'])]),
           'settings':asdict(cfg()),'baseline':chosen,'baseline_predictions_hash':digest(baseline),
           'input_limit':3584,'generation_limit':512,'initial_budget_audit':budget,'model_summaries':False,
           'scope':'original development only; no new independent confirmation claim'}
        save(root/'protocol.json',p);write_jsonl(root/'samples.jsonl',samples);write_jsonl(root/'baseline/predictions.jsonl',baseline)
        print(ds,'frozen QA',n,chosen['epoch'],chosen['teacher'],'initial over budget',sum(x['input_tokens']>3584 for x in budget),'max',max(x['input_tokens'] for x in budget),flush=True)


def inputs(root):
    p=load(root/'protocol.json');samples=read_jsonl(root/'samples.jsonl')
    require(p['source_hash']==source_hash() and p['entry_sha256']==file_hash(Path(__file__)),'Frozen code changed')
    require(p['samples_hash']==digest(samples),'Frozen development samples changed')
    require(adapter_hash(p['qa_model']['adapter'])==p['qa_adapter_hash'],'Model weights changed at frozen path')
    return p,samples


def binding(p,s,stage):return digest([p,s,stage])


def infer(args,stage):
    """逐题原子保存，先全部32B计划再独立3B QA；失败均进入总分母。"""
    model=None;previous=None
    for ds in ['wikitq','tabfact','fetaqa']:
        root=args.root/ds;p,samples=inputs(root);model_cfg=p['teacher_model' if stage=='plan' else 'qa_model']
        pending=[]
        for i,s in enumerate(samples):
            path=root/'R4'/stage/filename(i,s)
            if path.exists():require(load(path)['binding']==binding(p,s,stage),'Resume identity changed')
            else:pending.append((i,s,path))
        if pending and previous!=digest(model_cfg):
            if model is not None:
                del model;gc.collect()
                import torch
                torch.cuda.empty_cache()
            model=make_model(model_cfg);previous=digest(model_cfg)
            save(root/f'warmup-{stage}-{time.time_ns()}.json',model.generate([{'role':'system','content':'Return JSON.'},{'role':'user','content':'Return {"ready":true}.'}]))
        for i,s,path in pending:
            if stage=='plan':value=prepare(s,model,cfg())
            else:
                prior=load(root/'R4/plan'/filename(i,s));require(prior['binding']==binding(p,s,'plan'),'Preparation changed')
                value=qa_answer(s,prior['preparation'],model,cfg())
            save(path,{'binding':binding(p,s,stage),'preparation' if stage=='plan' else 'prediction':value})
            save(args.root/'progress.json',{'dataset':ds,'stage':stage,'index':i+1,'n':len(samples)})
            print(ds,stage,i+1,flush=True)
        if stage=='qa':write_jsonl(root/'R4/predictions.jsonl',[load(root/'R4/qa'/filename(i,s))['prediction'] for i,s in enumerate(samples)])


def verify(args):
    """真实tokenizer逐字重放全部计划和QA，再计算教师提示单因素对照。"""
    from transformers import AutoTokenizer
    require(__debug__,'Use Python without -O');reports={}
    for ds in ['wikitq','tabfact','fetaqa']:
        root=args.root/ds;p,samples=inputs(root)
        tt=AutoTokenizer.from_pretrained(p['teacher_model']['model'],local_files_only=True)
        qt=AutoTokenizer.from_pretrained(p['qa_model']['model'],local_files_only=True)
        for i,s in enumerate(samples):
            prep=load(root/'R4/plan'/filename(i,s))['preparation'];pred=load(root/'R4/qa'/filename(i,s))['prediction']
            replay=Recorded(prep['generation_trace'],tt,prep['failure']);rebuilt=prepare(s,replay,cfg());replay.finished()
            stable_equal(rebuilt,prep,['status','failure','operations','operation_chain','trace','evidence','condition_audit'])
            trace_equal(rebuilt['generation_trace'],prep['generation_trace']);metric_equal(rebuilt['metrics'],prep['metrics'])
            replay=Recorded(pred['generation_trace'],qt,pred['failure']);rebuilt=qa_answer(s,prep,replay,cfg());replay.finished()
            stable_equal(rebuilt,pred,['status','failure','answer','initial_messages','common_preparation_hash','method_hash','qa_method_hash','teacher_variant','qa_preset'])
            trace_equal(rebuilt['generation_trace'],pred['generation_trace']);metric_equal(rebuilt['metrics'],pred['metrics'])
        a,am,av=score(root,'baseline',samples,args.official);b,bm,bv=score(root,'R4',samples,args.official)
        require(digest(a)==p['baseline_predictions_hash'],'Baseline changed')
        paired=compare_freeform(a,b,samples,1000,2065) if av is None else paired_bootstrap(av,bv,10000,2065)
        reports[ds]={'baseline':am,'R4':bm,'paired':paired,'n':len(samples),'same_QA_weights_and_prompt':True,
            'new_plan_and_qa_predictions_replayed':len(samples),'passed':True,'human_factuality':None,
            'formal_test':False,'scope':'original development only; candidate selection remains exploratory'}
        save(root/'report.json',reports[ds]);print(ds,reports[ds],flush=True)
    save(args.root/'report.json',{'passed':True,'datasets':reports})


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('phase',choices=['freeze','plan','qa','verify'])
    for name in ['root','runs','repair','official']:p.add_argument('--'+name,type=Path,required=True)
    args=p.parse_args()
    if args.phase=='freeze':freeze(args)
    elif args.phase in ['plan','qa']:infer(args,args.phase)
    else:verify(args)


if __name__=='__main__':main()
