"""TabFact/FeTaQA开发表示对照；复用WikiTQ准备及QA，保留相同推理预算。

各阶段独立进程，避免同时驻留两套模型。FeTaQA自动相似度与AI事实支持
分开，所有产物禁止自动批准为训练监督。旧WikiTQ冻结源码不改写。
"""
import argparse
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import sys
import zipfile

from tableqa.data import digest,read_jsonl,write_jsonl,table_fingerprint
from tableqa.core import TableState
from tableqa.experiments import settings
from tableqa.inference import context,system_prompt
from tableqa.operation_language import FOUR_TYPES
from tableqa.evaluation import diagnostic_score,paired_bootstrap,quantile
from tableqa.models import make_model
from tableqa.reporting import freeform_metrics,compare_freeform
from tableqa.row_abstracts import CallLedger,_validated_call
from tableqa.representation import validate_judgment,audit_description
from scripts.run_representation_study import (save,load,filename,teacher,qa)
from scripts.verify_representation_study import Recorded,stable_equal,trace_equal,metric_equal
from tableqa.row_abstracts import predict_row_qa
from tableqa.representation import generate_descriptions,answer_arm


def freeze(root,dataset):
    """仅按ID、表指纹及可见长度选100题；训练重叠排除不使用答案。"""
    from transformers import AutoTokenizer
    if (root/'protocol.json').exists():raise ValueError('Preserve existing freeze')
    parent=root.parent
    candidates=read_jsonl(parent/(dataset+'-candidates.jsonl'))
    train=load(parent/(dataset+'-train-index.json'))
    fps=set(train['fingerprints']);tids=set(train['table_ids'])
    cfg=settings('A4',operation_protocol=FOUR_TYPES,compact=True,max_repairs=1)
    tokenizers=[AutoTokenizer.from_pretrained(load(root/(r+'-config.json'))['model'],local_files_only=True) for r in ['teacher','qa']]
    grouped={}
    for s in candidates:
        assert s['dataset']==dataset and s['split']=='validation'
        rank=digest([2052,'question',s['id']]);old=grouped.get(s['table_id'])
        if old is None or rank<old[0]:grouped[s['table_id']]=(rank,s)
    selected=[];seen=set();audit=[]
    for _,s in sorted(grouped.values(),key=lambda p:digest([2052,'table',p[1]['table_id']])):
        fp=table_fingerprint(s['table']);reason=None;counts=[]
        if s['table_id'] in tids or fp in fps:reason='train_table_overlap'
        elif fp in seen:reason='duplicate_table_content'
        else:
            messages=[{'role':'system','content':system_prompt('A4',operation_protocol=FOUR_TYPES)},
             {'role':'user','content':context(s,TableState.from_table(s['table']),[],'A4',True,True,1,operation_protocol=FOUR_TYPES)}]
            counts=[len(t.apply_chat_template(messages,tokenize=True,add_generation_prompt=True)) for t in tokenizers]
            if max(counts)>3584:reason='input_over_budget'
        audit.append({'id':s['id'],'table_id':s['table_id'],'reason':reason,'input_tokens':counts})
        if reason is None:
            seen.add(fp)
            if len(selected)<100:selected.append(s)
    if len(selected)!=100:raise ValueError(f'{dataset}: only {len(selected)} eligible independent tables')
    protocol={'study':'representation-extensions-v1','dataset':dataset,'n':100,'seed':2052,
      'development_only':True,'formal_test':False,'settings':asdict(cfg),'samples_sha256':digest(selected),
      'source_manifest_sha256':digest(load(Path(__file__).resolve().parents[1]/'source-manifest.json')),
      'selection':'one hash-ranked question per table; exclude train IDs/fingerprints; fit both real tokenizers; no reference/score selection',
      'candidate_questions':len(candidates),'candidate_tables':len(grouped),
      'data_provenance':load(parent/'data-provenance.json')[dataset],
      'data_hashes':{name:hashlib.sha256((parent/name).read_bytes()).hexdigest() for name in [dataset+'-candidates.jsonl',dataset+'-train-index.json']},
      'eligible_distinct_tables':len(seen),'selection_audit':digest(audit),
      'same_inference_as_WikiTQ':True,'budgets':{'input':3584,'output':512,'repairs':1,'summary_calls':64},
      'teacher_config':load(root/'teacher-config.json'),'qa_config':load(root/'qa-config.json'),
      'metrics':'label accuracy' if dataset=='tabfact' else 'corpus SacreBLEU; macro ROUGE F1; failures empty; no human factuality score',
      'training_approved':False}
    write_jsonl(root/'samples.jsonl',selected);write_jsonl(root/'selection-audit.jsonl',audit)
    save(root/'protocol.json',protocol)
    print(json.dumps({'frozen':dataset,'n':100,'eligible':len(seen)}),flush=True)


def report(root,p,samples):
    """全量与公共准备成功子组分开；自由文本不称答案准确率。"""
    outputs={a:read_jsonl(root/(a+'-predictions.jsonl')) for a in ['table','template','model']}
    common=[load(root/'teacher'/filename(i,s)) for i,s in enumerate(samples)]
    result={'dataset':p['dataset'],'n':100,'development_only':True,'formal_test':False,'arms':{},'paired':{},
      'prepared':sum(c['preparation']['status']=='prepared' for c in common),
      'summary_complete':sum(c['preparation']['status']=='prepared' and c['summary']['status']=='ok' for c in common),
      'human_factuality':None}
    for arm,rows in outputs.items():
        assert [r['id'] for r in rows]==[s['id'] for s in samples]
        metrics=({'accuracy':sum(diagnostic_score(r,s) for r,s in zip(rows,samples))/100} if p['dataset']=='tabfact' else freeform_metrics(rows,samples))
        costs={}
        for key in ['model_calls','input_tokens','output_tokens','model_seconds','total_seconds']:
            values=[r['metrics'][key] for r in rows];known=[v for v in values if v is not None]
            costs[key]={'mean_all':sum(known)/100 if len(known)==100 else None,'known_n':len(known),'sum_known':sum(known)}
        result['arms'][arm]={'metrics':metrics,'success':sum(r['status']=='ok' for r in rows),'cost':costs,
         'p50_stage_sum':quantile([r['metrics']['total_seconds'] for r in rows],.5),
         'p95_stage_sum':quantile([r['metrics']['total_seconds'] for r in rows],.95)}
    for control in ['table','template']:
        if p['dataset']=='tabfact':
            result['paired']['model_minus_'+control]=paired_bootstrap([diagnostic_score(r,s) for r,s in zip(outputs[control],samples)], [diagnostic_score(r,s) for r,s in zip(outputs['model'],samples)],10000,2052)
        else:result['paired']['model_minus_'+control]=compare_freeform(outputs[control],outputs['model'],samples,1000,2052)
    complete=[i for i,c in enumerate(common) if c['preparation']['status']=='prepared' and c['summary']['status']=='ok']
    result['summary_complete_subset']={'n':len(complete),'selection_independent_of_scores':True,'arms':{}}
    if complete:
        refs=[samples[i] for i in complete]
        for arm,rows in outputs.items():
            sub=[rows[i] for i in complete]
            result['summary_complete_subset']['arms'][arm]=({'accuracy':sum(diagnostic_score(r,s) for r,s in zip(sub,refs))/len(sub)} if p['dataset']=='tabfact' else freeform_metrics(sub,refs))
    result['timing_scope']='sum of warm preparation/representation/QA stages; excludes loading and offline review; not continuous online service wall time'
    save(root/'report.json',result)
    (root/'report.md').write_text('# '+p['dataset']+' 开发表示对照\n\n```json\n'+json.dumps(result,ensure_ascii=False,indent=2)+'\n```\n',encoding='utf-8')
    print(json.dumps({'reported':p['dataset'],'metrics':{a:r['metrics'] for a,r in result['arms'].items()}},ensure_ascii=False),flush=True)


def verify(root,p,samples):
    """完整重建全部实际输入、执行与预测；使用真实tokenizer核对预算。"""
    from transformers import AutoTokenizer
    tt=AutoTokenizer.from_pretrained(p['teacher_config']['model'],local_files_only=True)
    qt=AutoTokenizer.from_pretrained(p['qa_config']['model'],local_files_only=True)
    cfg=settings(**p['settings']);count=0
    outputs={a:read_jsonl(root/(a+'-predictions.jsonl')) for a in ['table','template','model']}
    for i,s in enumerate(samples):
        c=load(root/'teacher'/filename(i,s));prep=c['preparation'];summary=c['summary']
        replay=Recorded(prep['generation_trace'],tt,prep['failure'])
        rebuilt=predict_row_qa(s,replay,cfg,preparation_only=True);replay.finished()
        stable_equal(rebuilt,prep,['status','failure','operations','operation_chain','trace','evidence'])
        trace_equal(rebuilt['generation_trace'],prep['generation_trace']);metric_equal(rebuilt['metrics'],prep['metrics'])
        replay=Recorded(summary['generation_trace'],tt,summary['failure'])
        rebuilt=generate_descriptions(s,prep,replay,cfg);replay.finished()
        stable_equal(rebuilt,summary,['status','failure','descriptions']);trace_equal(rebuilt['generation_trace'],summary['generation_trace'])
        for arm in outputs:
            prediction=load(root/'qa'/arm/filename(i,s));assert prediction==outputs[arm][i]
            replay=Recorded(prediction['generation_trace'],qt,prediction['failure'])
            rebuilt=answer_arm(s,prep,summary,arm,replay,cfg);replay.finished()
            stable_equal(rebuilt,prediction,['status','failure','answer','initial_messages','common_preparation_hash','summary_hash'])
            trace_equal(rebuilt['generation_trace'],prediction['generation_trace']);metric_equal(rebuilt['metrics'],prediction['metrics']);count+=1
    before=load(root/'report.json');report(root,p,samples);assert before==load(root/'report.json')
    save(root/'verification.json',{'passed':True,'n':100,'predictions_replayed':count,'reports_recomputed_exactly':True})


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('phase',choices=['freeze','teacher','qa','report','verify']);ap.add_argument('--root',type=Path,required=True);ap.add_argument('--dataset',choices=['tabfact','fetaqa'],required=True)
    args=ap.parse_args();root=args.root.resolve()
    if args.phase=='freeze':freeze(root,args.dataset);return
    p=load(root/'protocol.json');samples=read_jsonl(root/'samples.jsonl')
    assert p['dataset']==args.dataset and len(samples)==100 and digest(samples)==p['samples_sha256']
    for name,sha in p['data_hashes'].items():assert hashlib.sha256((root.parent/name).read_bytes()).hexdigest()==sha
    source=Path(__file__).resolve().parents[1];manifest=load(source/'source-manifest.json')
    assert digest(manifest)==p['source_manifest_sha256']
    for name,sha in manifest.items():assert hashlib.sha256((source/name).read_bytes()).hexdigest()==sha
    for role in ['teacher','qa']:assert load(root/(role+'-config.json'))==p[role+'_config']
    cfg=settings(**p['settings'])
    if args.phase=='teacher':teacher(root,p,samples,cfg)
    elif args.phase=='qa':qa(root,p,samples,cfg)
    elif args.phase=='report':report(root,p,samples)
    else:verify(root,p,samples)


if __name__=='__main__':main()
