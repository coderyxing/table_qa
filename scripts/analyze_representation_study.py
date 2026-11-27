"""离线补充表示消融的成本核对、失败分类和案例；不修改冻结实验。

补充分析标为post-hoc。返回token直接逐次累加；LocalModel输入预检拒绝
不发生GPU生成，单列逻辑尝试与真实返回调用，不把未知后端异常补成零。
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from tableqa.data import digest, read_jsonl
from tableqa.evaluation import paired_bootstrap


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def token_cost(events):
    """从原始调用核算返回token和拒绝；对真正未知异常保留不完整标记。"""
    responses=[e['response'] for e in events if e['response'] is not None]
    refused=[e for e in events if e['response'] is None and
             (e.get('error') or '').startswith('ContextLimitError:')]
    unknown=len(events)-len(responses)-len(refused)
    return {'attempted_calls':len(events),'returned_calls':len(responses),
            'input_budget_refusals_before_gpu':len(refused),'unknown_backend_calls':unknown,
            'returned_input_tokens':sum(r['input_tokens'] for r in responses),
            'returned_output_tokens':sum(r['output_tokens'] for r in responses),
            'model_token_cost_complete':unknown==0}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,required=True)
    args=parser.parse_args();root=args.root.resolve()
    assert load(root/'cpu-verification/report.json')['passed']
    report=load(root/'report.json');samples=read_jsonl(root/'samples.jsonl')
    assert len(samples)==report['n']==100
    common={load(p)['preparation']['id']:load(p) for p in (root/'teacher').glob('*.json')}
    predictions={a:read_jsonl(root/(a+'-predictions.jsonl')) for a in ('table','template','model')}
    scores={}
    for arm in predictions:
        scores[arm]={r['id']:r['score'] for r in load(root/'official'/arm/'scores.json')['scores']}
    preparation_events=[e for item in common.values() for e in item['preparation']['generation_trace']]
    summary_events=[e for item in common.values() for e in item['summary']['generation_trace']]
    qa_events={a:[e for p in rows for e in p['generation_trace']] for a,rows in predictions.items()}
    group_cost={}
    for arm in predictions:
        events=preparation_events+qa_events[arm]+(summary_events if arm=='model' else [])
        cost=token_cost(events)
        cost.update(mean_returned_input_tokens=cost['returned_input_tokens']/100,
                    mean_returned_output_tokens=cost['returned_output_tokens']/100,
                    common_preparation_charged=True,
                    pipeline_time_is_sum_of_separately_measured_stages=True)
        group_cost[arm]=cost
    expected_fields=sum(len(row['fields']) for item in common.values() for row in item['rows'])
    delivered_fields=sum(len(row['fields']) for item in common.values() for row in item['summary']['descriptions'])
    summary_errors=Counter(e['error'].split(':',1)[0] for e in summary_events if not e['accepted'])
    preparation_errors=Counter(e['error'].split(':',1)[0] for e in preparation_events if not e['accepted'])
    subgroups={}
    for sample in samples:
        item=common[sample['id']]
        count=len(item['rows'])
        group=('preparation_failed' if item['preparation']['status']!='prepared' else
               'empty' if count==0 else 'one_row' if count==1 else 'rows_2_to_5' if count<=5 else 'rows_6_plus')
        entry=subgroups.setdefault(group,{'n':0,'correct':Counter()})
        entry['n']+=1
        for arm in predictions:entry['correct'][arm]+=scores[arm][sample['id']]
    cases=[]
    for sample in sorted(samples,key=lambda s:digest(['posthoc-case',s['id']])):
        key=sample['id'];value={a:scores[a][key] for a in scores}
        if len(set(value.values()))==1:continue
        item=common[key]
        cases.append({'id':key,'question':sample['question'],'reference':sample['reference'],
            'scores':value,'rows':item['rows'],'descriptions':item['summary']['descriptions'],
            'summary_failure':item['summary']['failure'],
            'answers':{a:next(p['answer'] for p in rows if p['id']==key) for a,rows in predictions.items()}})
    flagged=[]
    for path in sorted((root/'review').glob('*.json')):
        review=load(path);judgment=review['result']['judgment']
        if judgment is not None and not judgment['supported']:
            flagged.append({'id':review['id'],'arms':review['assignments'],'row_id':review['result']['row_id'],
                            'issues':judgment['issues'],'review_path':path.relative_to(root).as_posix()})
    # 条件分析在QA答案产生之前定义子组，避免只看模型答对的题。
    description_complete=[s['id'] for s in samples if common[s['id']]['preparation']['status']=='prepared'
                          and common[s['id']]['summary']['status']=='ok']
    conditional={'selection':'common preparation and model descriptions complete, independent of QA score',
                 'n':len(description_complete),'post_hoc':True}
    if description_complete:
        conditional['accuracy']={a:sum(scores[a][key] for key in description_complete)/len(description_complete) for a in scores}
        conditional['paired']={f'model_minus_{control}':paired_bootstrap(
            [scores[control][key] for key in description_complete],
            [scores['model'][key] for key in description_complete],10000,2052) for control in ('table','template')}
    annotation={'post_hoc':True,'formal_test':False,'n':100,
        'protocol_hash':digest(load(root/'protocol.json')),
        'original_report_sha256':hashlib.sha256((root/'report.json').read_bytes()).hexdigest(),
        'pipeline_stage_sum_cost':group_cost,
        'actual_unique_inference':token_cost(preparation_events+summary_events+[e for events in qa_events.values() for e in events]),
        'field_surface_coverage':{'source_fields_after_successful_preparation':expected_fields,
            'fields_delivered_in_accepted_model_descriptions':delivered_fields,
            'delivered_fraction':delivered_fields/expected_fields if expected_fields else None,
            'accepted_description_surface_coverage':1.0 if delivered_fields else None,
            'semantic_truth_not_proven':True},
        'rejected_summary_attempt_errors':dict(summary_errors),
        'rejected_preparation_attempt_errors':dict(preparation_errors),
        'row_count_subgroups':subgroups,'AI_flagged_cases':flagged,
        'description_complete_conditional_analysis':conditional,
        'differing_answer_cases':cases,
        'review_scope':'AI review covers all delivered accepted row descriptions and template texts; rejected raw replies are retained and mechanically classified, not assigned human semantic labels',
        'latency_scope':'warm stage-time sum, excluding model loading/switching/scheduling; not directly measured continuous online end-to-end service latency',
        'decision':'development_support_under_frozen_gate' if report['development_gate_passed'] else 'do_not_claim_gain_or_scale_training_from_this_study'}
    path=root/'posthoc-analysis.json'
    if path.exists():raise ValueError('Preserve prior supplemental analysis')
    path.write_text(json.dumps(annotation,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'posthoc_complete':True,'different_answer_cases':len(cases),'AI_flags':len(flagged),
                      'decision':annotation['decision']},ensure_ascii=False))


if __name__=='__main__':main()
