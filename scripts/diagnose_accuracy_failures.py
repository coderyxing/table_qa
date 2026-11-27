"""对冻结提分实验作离线故障归因，不重写历史分数、不调用生成模型。

历史状态用归档自身的执行器重放，避免当前修复改变过去的证据。模型选行与
语义错误只列为待审案例；表面答案覆盖、空结果及程序成功都不是真值证明。
"""
import argparse
from collections import Counter
import importlib.util
import json
from pathlib import Path
import sys

from tableqa.data import digest, read_jsonl, write_jsonl
from tableqa.accuracy import contradictory_equalities
from tableqa.evaluation import diagnostic_score
from scripts.run_representation_study import load, save


def frozen_executor(root):
    """显式加载归档执行器；不将旧模块放入当前tableqa包或修改其全局变量。"""
    path=root/'source/tableqa/core.py'
    if not path.exists():raise ValueError('Frozen core.py is required for historical audit')
    spec=importlib.util.spec_from_file_location('_historical_accuracy_core',path)
    module=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=module
    spec.loader.exec_module(module)
    return module


def failure_category(failure):
    """机械失败按互斥类别计数，不把数据含脏值本身叫作代码bug。"""
    if not failure:return 'none'
    text=failure['message']
    if failure['type']=='ContextLimitError':return 'input_context_limit'
    if text.startswith('QA_SCHEMA:'):return 'qa_schema'
    if failure['type']=='JSONDecodeError':return 'invalid_json'
    if 'number' in text.casefold() or 'numeric' in text.casefold():return 'numeric_parse_or_type'
    if 'budget' in text.casefold():return 'operation_budget'
    if 'feedback' in text.casefold():return 'feedback_boundary'
    if 'dependenc' in text.casefold() or 'unavailable columns' in text.casefold():return 'column_dependency'
    return 'plan_contract_or_other'


def aligned(samples,rows):
    """完全覆盖且顺序一致；审核脚本也不能静默丢题。"""
    expected=[(s['dataset'],s['id']) for s in samples]
    actual=[(s['dataset'],s['id']) for s in rows]
    if len(set(actual))!=len(actual) or actual!=expected:raise ValueError('Exact ordered coverage required')


def preparations(folder,variant,samples):
    """A沿用原准备，direct不产生教师计划；按身份而不是文件排序对齐。"""
    if variant=='direct':return [None]*len(samples)
    owner='baseline' if variant=='A' else variant
    values=[load(p) for p in (folder/owner/'plan').glob('*.json')]
    index={(r['preparation']['dataset'],r['preparation']['id']):r for r in values}
    if len(index)!=len(values) or set(index)!={(s['dataset'],s['id']) for s in samples}:
        raise ValueError('Exact preparation coverage required')
    result=[]
    for s in samples:
        r=index[(s['dataset'],s['id'])]
        if r['sample_hash']!=digest(s):raise ValueError('Preparation is not bound to source')
        result.append(r['preparation'])
    return result


def scores(folder,variant,samples,predictions):
    """短答只读已绑定官方报告，FeTaQA不制造二值准确率。"""
    ds=samples[0]['dataset']
    if ds=='fetaqa':return None
    if ds=='tabfact':return [diagnostic_score(p,s) for p,s in zip(predictions,samples)]
    report=load(folder/variant/'official/scores.json')
    if report['predictions_structured_sha256']!=digest(sorted(predictions,key=lambda p:(p['dataset'],p['id']))):
        raise ValueError('Official scoring identity mismatch')
    index={r['id']:r['score'] for r in report['scores']}
    if set(index)!={s['id'] for s in samples}:raise ValueError('Official score coverage differs')
    return [index[s['id']] for s in samples]


def audit(root,output):
    """阶段、数据集、方法逐层汇总，所有逐题观察均保留待审限定。"""
    core=frozen_executor(root);summary={};cases=[]
    for phase in ['development','confirmation','training']:
        for dataset in ['wikitq','tabfact','fetaqa']:
            folder=root/phase/dataset
            if not folder.exists():continue
            samples=read_jsonl(folder/'samples.jsonl')
            key=phase+'/'+dataset;group={};budget_flags={}
            for variant in ['baseline','A','AB','ABC','direct']:
                path=folder/variant/'predictions.jsonl'
                if not path.exists():continue
                predictions=read_jsonl(path);aligned(samples,predictions)
                plans=preparations(folder,variant,samples)
                values=scores(folder,variant,samples,predictions)
                prep_errors=Counter();qa_errors=Counter();error_messages=Counter()
                empty=Counter();repairs=Counter();successful=0;correct=0;limit_hits=0;conflicts=Counter()
                oversized=set();numeric_values=[]
                for i,(s,pred,prep) in enumerate(zip(samples,predictions,plans)):
                    success=pred['status']=='ok';successful+=success
                    if values is not None:correct+=values[i]
                    if prep is None:
                        row_count=len(s['table']['rows']);column_count=len(s['table']['headers'])
                        prep_failed=False;prep_category='none'
                    else:
                        prep_failed=prep['status']!='prepared'
                        prep_category=failure_category(prep.get('failure'))
                        if prep_failed:
                            prep_errors[prep_category]+=1
                            error_messages[prep['failure']['message']]+=1
                            row_count=column_count=None
                            if prep_category=='input_context_limit':oversized.add(s['id'])
                            if prep_category=='numeric_parse_or_type':numeric_values.append(prep['failure']['message'])
                        else:
                            state,_=core.run_plan(core.TableState.from_table(s['table']),prep['operations'])
                            row_count=len(state.rows);column_count=len(state.columns)
                        repairs['plan_repair_used']+=bool(prep['metrics']['repairs'])
                    if not success and not prep_failed:
                        qa_errors[failure_category(pred.get('failure'))]+=1
                    if row_count==0:
                        empty['n']+=1;empty['qa_failed']+=not success
                        if values is not None:empty['correct']+=values[i]
                    equality_conflicts=[] if prep is None else contradictory_equalities(prep['operations'])
                    if equality_conflicts:
                        conflicts['n']+=1
                        conflicts['empty_result']+=row_count==0
                        if values is not None:conflicts['correct']+=values[i]
                    if row_count is not None and row_count>0:
                        empty['nonempty_n']+=1
                        if values is not None:empty['nonempty_correct']+=values[i]
                    for e in ([] if prep is None else prep['generation_trace'])+pred['generation_trace']:
                        limit_hits+=bool(e.get('response') and e['response'].get('output_limit_hit'))
                    if prep_failed or not success or values is None or values[i]!=1:
                        cases.append({'phase':phase,'dataset':dataset,'variant':variant,'id':s['id'],
                            'question':s['question'],'reference_offline_only':s['reference'],
                            'prediction':pred['answer'],'score':None if values is None else values[i],
                            'source_rows':len(s['table']['rows']),'source_columns':len(s['table']['headers']),
                            'retained_rows':row_count,'retained_columns':column_count,
                            'preparation_category':prep_category,'preparation_failure':None if prep is None else prep.get('failure'),
                            'qa_failure':pred.get('failure') if not prep_failed else None,
                            'operations':None if prep is None else prep['operations'],
                            'equality_conflicts':equality_conflicts,
                            'human_semantic_review':None,'inference':False})
                result={'n':len(samples),'prepared':len(samples)-sum(prep_errors.values()),'qa_success':successful,
                    'preparation_failures':dict(prep_errors),'qa_failures_after_preparation':dict(qa_errors),
                    'top_preparation_errors':error_messages.most_common(15),'empty_result':dict(empty),
                    'repairs':dict(repairs),'output_limit_hit_attempts':limit_hits,
                    'contradictory_equalities':dict(conflicts),
                    'numeric_failure_messages':numeric_values}
                if values is not None:
                    result.update(correct=correct,accuracy=correct/len(samples),
                        accuracy_given_qa_success=correct/successful if successful else None,
                        warning='conditional accuracy is not the full-set score')
                group[variant]=result;budget_flags[variant]=oversized
            if 'baseline' in group:
                for variant in ['A','AB','ABC']:
                    if variant in group:
                        group[variant]['new_input_context_failures_vs_baseline']=len(budget_flags[variant]-budget_flags['baseline'])
            summary[key]=group
    save(output/'summary.json',{'posthoc':True,'new_model_inference':False,'historical_scores_changed':False,
                              'groups':summary})
    write_jsonl(output/'case-review.jsonl',cases)
    print(json.dumps(summary,ensure_ascii=False,indent=2))


def numeric_counterfactual(root,output):
    """固定同一候选计划，只替换数值解析器；恢复执行不等于恢复答案正确。"""
    from tableqa import core as current
    from tableqa.inference import parse
    from tableqa.operation_language import decode_operations,FOUR_TYPES
    old=frozen_executor(root);changes=[];checked=0;skipped=0
    for phase in ['development','confirmation','training']:
        for dataset in ['wikitq','tabfact','fetaqa']:
            folder=root/phase/dataset
            if not folder.exists():continue
            samples=read_jsonl(folder/'samples.jsonl')
            for variant in ['baseline','AB','ABC']:
                if not (folder/variant/'plan').exists():continue
                for sample,prep in zip(samples,preparations(folder,variant,samples)):
                    if prep['status']=='prepared':ops=prep['operations']
                    else:
                        responses=[e['response'] for e in prep['generation_trace'] if e.get('response')]
                        if not responses:skipped+=1;continue
                        try:ops=decode_operations(parse(responses[-1]['text']).get('operations'),FOUR_TYPES)
                        except (ValueError,TypeError,KeyError):skipped+=1;continue
                        if (len(ops)>8 or ops[-1]['op']!='abstract' or
                                any(o.get('requires_feedback') for o in ops[1:])):
                            skipped+=1;continue
                    outcomes=[]
                    for core in [old,current]:
                        try:
                            state,_=core.run_plan(core.TableState.from_table(sample['table']),ops)
                            outcomes.append({'status':'executed','signature':state.signature()})
                        except (ValueError,TypeError,KeyError) as exc:
                            outcomes.append({'status':'failed','error':str(exc)})
                    checked+=1
                    before,after=outcomes
                    changed=(before['status']!=after['status'] or (before['status']=='executed' and before['signature']!=after['signature']))
                    if changed:
                        changes.append({'phase':phase,'dataset':dataset,'variant':variant,'id':sample['id'],
                            'sample_hash':digest(sample),'operations':ops,'before':before,'after':after,
                            'new_answer_score':None})
    result={'posthoc':True,'same_candidate_only':True,'checked_plans':checked,'skipped_invalid_or_unavailable':skipped,
            'recovered_execution':sum(c['before']['status']=='failed' and c['after']['status']=='executed' for c in changes),
            'newly_rejected_unsafe_numeric_parse':sum(c['before']['status']=='executed' and c['after']['status']=='failed' for c in changes),
            'historical_scores_changed':False,'new_model_inference':False,'changes':changes}
    result['recovered_distinct_sources']=len({(c['dataset'],c['id']) for c in changes
        if c['before']['status']=='failed' and c['after']['status']=='executed'})
    save(output/'numeric-parser-counterfactual.json',result)


def gate_counterfactual(root,output):
    """用同一旧输出重算审核状态，不填写任何审核标签，也不批准训练。"""
    from tableqa.accuracy_training import validate_training_source,pilot_gate
    groups={}
    for dataset in ['tabfact','fetaqa']:
        folder=root/'training'/dataset
        samples=read_jsonl(folder/'samples.jsonl');preds=read_jsonl(folder/'ABC/predictions.jsonl')
        aligned(samples,preds);plans=preparations(folder,'ABC',samples)
        values=scores(folder,'ABC',samples,preds);outcomes=Counter()
        for i,(s,pred,prep) in enumerate(zip(samples,preds,plans)):
            try:validate_training_source(s,prep,pred,None,None if values is None else values[i])
            except ValueError as exc:outcomes[getattr(exc,'code','record_or_replay_failed')]+=1
            else:raise AssertionError('Missing review unexpectedly approved a source')
        pending=sum(outcomes[k] for k in ['review_missing','review_stale','review_incomplete','human_review_missing'])
        groups[dataset]={'weak_answer_pass':sum(values) if values is not None else None,
            'valid_qa_outputs':sum(p['status']=='ok' for p in preds),'outcomes':dict(outcomes),
            'gate':pilot_gate(100,0,True,pending_review=pending)}
    save(output/'training-gate-counterfactual.json',{'posthoc':True,'review_labels_supplied':False,
          'historical_gate_files_changed':False,'groups':groups})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    args=p.parse_args()
    if args.output.exists():raise ValueError('Use a fresh audit output directory')
    audit(args.root,args.output)
    numeric_counterfactual(args.root,args.output)
    gate_counterfactual(args.root,args.output)


if __name__=='__main__':main()
