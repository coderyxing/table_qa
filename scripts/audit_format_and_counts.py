"""原四集400开发输出的格式/计数CPU复核，零新模型调用，不改历史文件。"""
import argparse
from copy import deepcopy
import csv
import hashlib
import importlib.util
import json
from pathlib import Path
import statistics

from tableqa.core import TableState, run_plan, validate_plan
from tableqa.count_audit import audit_counts
from tableqa.data import digest, write_jsonl
from tableqa.inference import parse
from tableqa.operation_language import decode_operations
from tableqa.response_format import decode_response, VERSION
from tableqa.row_abstracts import validate_answer


def audit(output):
    if output.exists():raise ValueError('Preserve prior offline audit')
    output.mkdir(parents=True)
    manifests = {};groups = {};all_cases = []

    def read(path, lines=False):
        raw=path.read_bytes();manifests[str(path)]=hashlib.sha256(raw).hexdigest()
        return [json.loads(s) for s in raw.decode('utf-8').splitlines() if s.strip()] if lines else json.loads(raw)

    def aligned(samples, rows):
        if len(rows)!=100 or len({r['id'] for r in rows})!=100 or [s['id'] for s in samples]!=[r['id'] for r in rows]:
            raise ValueError('Exact original100 coverage/order required')

    for ds in ('wikitq','tabfact','fetaqa','hitab'):
        if ds=='hitab':
            root=Path('runs/hitab-official-qa-candidate-20261118/final-verified/evaluation')
            samples=read(root/'samples.jsonl',True);predictions=read(root/'checkpoint-64/chain-predictions.jsonl',True)
            preparations=read(root/'preparations.jsonl',True)
        else:
            root=Path('runs/teacher-contract-v3b-20261116/final-verified')/ds
            samples=read(root/'samples.jsonl',True);predictions=read(root/'baseline/predictions.jsonl',True)
            folder=(Path('runs/accuracy-repair-goal-20261113/development-fetaqa-verified/development/fetaqa/R2/plan')
                if ds=='fetaqa' else Path('runs/accuracy-repair-goal-20261113/completed-512-artifacts-20261115/development')/ds/'R2/plan')
            preparations=[read(p)['preparation'] for p in sorted(folder.glob('*.json'))]
        aligned(samples,predictions)
        if len(preparations)!=100 or len({p['id'] for p in preparations})!=100:
            raise ValueError('Exact100 original plans required')
        indexed={p['id']:p for p in preparations};normalized=[];cases=[]
        for sample,original in zip(samples,predictions):
            p=indexed[sample['id']]
            if original['common_preparation_hash']!=digest(p):
                raise ValueError('Prediction belongs to another preparation')
            _,trace=run_plan(TableState.from_table(sample['table']),p['operations'])
            if trace!=p['trace']:raise ValueError('Original executed trace did not independently replay')
            counts=audit_counts(trace)
            if any(not x['matches_actual_data_rows'] for x in counts):
                raise ValueError('A count differs from its actual input domain')
            candidate=deepcopy(original);qa=[e for e in original['generation_trace'] if e['phase']=='qa']
            parsed=[]
            for e in qa:
                if e.get('response') is None:
                    parsed.append({'backend_failed':True});continue
                try:
                    result=decode_response(e['response']['text'],output_limit_hit=e['response'].get('output_limit_hit'))
                    answer=validate_answer(result['value'],sample['task'])
                    parsed.append({'valid':True,'audit':result['audit'],'answer':answer})
                except (ValueError,KeyError,TypeError) as exc:
                    parsed.append({'valid':False,'error':str(exc)})
            # 单次实际QA可精确离线复核。多次失败的修复消息可能随解析器而变，
            # 没有逐字消息重放时不得把缓存回复当新端到端运行结果。
            exact_single = len(qa)==1 and parsed[0].get('valid',False)
            if exact_single:
                candidate.update(status='ok',answer=parsed[0]['answer'],failure=None)
            plan_format_candidates=[]
            for e in p['generation_trace']:
                if e.get('response') is None:continue
                text=e['response']['text']
                try:parse(text)
                except (ValueError,TypeError):
                    try:
                        result=decode_response(text,output_limit_hit=e['response'].get('output_limit_hit'))
                        ops=decode_operations(result['value'].get('operations'),p['operation_protocol'])
                        if len(ops)>8 or ops[-1]['op']!='abstract' or any(op.get('requires_feedback') for op in ops[1:]):
                            raise ValueError('Not a complete legal bounded plan')
                        initial=TableState.from_table(sample['table']);validate_plan(initial,ops);run_plan(initial,ops)
                        plan_format_candidates.append({'syntax_and_execution_recoverable':True,'audit':result['audit'],
                                                       'qa_not_generated_here':True,'not_counted_as_correct':True})
                    except (ValueError,KeyError,TypeError):pass
            normalized.append(candidate)
            cases.append({'dataset':ds,'id':sample['id'],'original_status':original['status'],
                          'candidate_status':candidate['status'],'answer_changed':candidate['answer']!=original['answer'],
                          'qa_attempts':len(qa),'qa_parse_checks':parsed,'count_checks':counts,
                          'plan_format_candidates':plan_format_candidates,
                          'multi_attempt_counterfactual_not_claimed':len(qa)>1})
        aligned(samples,normalized)
        group=output/ds;group.mkdir()
        write_jsonl(group/'samples.jsonl',samples);write_jsonl(group/'predictions.jsonl',normalized)
        if ds=='wikitq':
            # 复用已验签的官方语法移植；不换算法、不清理预测内容。
            original_scores=read(root/'baseline/official/scores.json')
            evaluator=root/'baseline/official/official_evaluator_py3.py'
            raw=evaluator.read_bytes();manifests[str(evaluator)]=hashlib.sha256(raw).hexdigest()
            if manifests[str(evaluator)]!=original_scores['converted_sha256']:raise ValueError('Official evaluator differs')
            spec=importlib.util.spec_from_file_location('_format_audit_wtq',evaluator)
            official=importlib.util.module_from_spec(spec);spec.loader.exec_module(official)
            targets={};tagged=Path('runs/chapter3-representation-dev-20261112/raw/tagged/data')
            selected={s['id'] for s in samples}
            for path in sorted(tagged.glob('*.tagged')):
                manifests[str(path)]=hashlib.sha256(path.read_bytes()).hexdigest()
                with path.open(encoding='utf-8') as stream:
                    for row in csv.DictReader(stream,delimiter='\t',quoting=csv.QUOTE_NONE):
                        if row['id'] in selected:
                            targets[row['id']]=(official.tsv_unescape_list(row['targetValue']),official.tsv_unescape_list(row['targetCanon']))
            if set(targets)!=selected:raise ValueError('Missing original development canonical targets')
            def score(row,sample):
                target,canonical=targets[sample['id']]
                return int(row['status']=='ok' and official.check_denotation(official.to_value_list(target,canonical),
                           official.to_value_list([str(v) for v in row['answer']])))
            equivalent={text:official.check_denotation(official.to_value_list(['100'],['100']),
                        official.to_value_list([text])) for text in ['100','100.0','100.00']}
            groups.setdefault(ds,{})['official_numeric_equivalence']=equivalent
        elif ds=='tabfact':
            def score(row,sample):
                return int(row['status']=='ok' and type(row['answer']) is int and row['answer']==sample['reference'])
        elif ds=='hitab':
            from tableqa.hitab_evaluation import OfficialHiTabScorer
            scorer=OfficialHiTabScorer('runs/hitab-extension-20261117/raw')
            def score(row,sample):return scorer.score(row['answer'],sample['reference'],status=row['status'])
        if ds=='fetaqa':
            from tableqa.reporting import freeform_metrics
            scores={'baseline':freeform_metrics(predictions,samples),'candidate':freeform_metrics(normalized,samples)}
            successful=[(s,p) for s,p in zip(samples,predictions) if p['status']=='ok']
            groups.setdefault(ds,{})['length_diagnostic']={
                'successful_sources':len(successful),
                'prediction_median_whitespace_words':statistics.median(len(p['answer'].split()) for s,p in successful),
                'reference_median_whitespace_words_on_same_sources':statistics.median(len(s['reference'].split()) for s,p in successful),
                'verbosity_or_factuality_not_proven':True}
        else:
            baseline=[score(p,s) for p,s in zip(predictions,samples)];values=[score(p,s) for p,s in zip(normalized,samples)]
            scores={'baseline_accuracy':sum(baseline)/100,'candidate_accuracy':sum(values)/100,
                    'changed_official_scores':sum(a!=b for a,b in zip(baseline,values))}
        groups.setdefault(ds,{}).update(total_sources=100,qa_attempts=sum(c['qa_attempts'] for c in cases),
            original_failures=sum(p['status']!='ok' for p in predictions),
            answers_changed=sum(c['answer_changed'] for c in cases),
            qa_repair_actions=sum(bool(v.get('audit',{}).get('actions')) for c in cases for v in c['qa_parse_checks']),
            count_aggregates_checked=sum(len(c['count_checks']) for c in cases),
            plan_format_candidates=sum(len(c['plan_format_candidates']) for c in cases),metrics=scores)
        if ds=='tabfact':
            counts={k:0 for k in ('true_positive','true_negative','false_positive','false_negative','failed_gold_true','failed_gold_false')}
            for sample,prediction in zip(samples,predictions):
                if prediction['status']!='ok':
                    counts['failed_gold_true' if sample['reference'] else 'failed_gold_false']+=1
                else:
                    counts[('true_' if prediction['answer']==sample['reference'] else 'false_')+
                           ('positive' if prediction['answer'] else 'negative')]+=1
            groups[ds]['label_diagnostic']={'counts':counts,
                'predicted_true':sum(p['status']=='ok' and p['answer']==1 for p in predictions),
                'predicted_false':sum(p['status']=='ok' and p['answer']==0 for p in predictions),
                'gold_true':sum(s['reference']==1 for s in samples),'not_a_causal_bias_proof':True}
        all_cases.extend(cases)
    # 源文件在所有读取及指标计算后重新验签，防止事后覆盖原结果。
    for name,h in manifests.items():
        if hashlib.sha256(Path(name).read_bytes()).hexdigest()!=h:raise ValueError('Historical file changed')
    result={'scope':'existing original development400 offline audit only; not new test inference',
            'format_protocol':VERSION,'groups':groups,'new_model_calls':0,'count_mismatches':0,
            'original_files_preserved':len(manifests),'official_evaluation_unchanged':True,
            'default_changed':False,'independent_scores_changed':False}
    write_jsonl(output/'cases.jsonl',all_cases)
    for name,value in [('report.json',result),('input-sha256.json',manifests)]:
        (output/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False))
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();audit(a.output)
