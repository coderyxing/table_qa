"""只读汇总已完成HiTab独立确认的调用、token、错误及阶段计时。

不调用模型、不重新解释答案、不修改主报告或配置。共享教师只计一次；
预算拒绝与实际生成分开。阶段耗时之和不冒充重新测量的在线端到端延迟。
"""
import argparse
from collections import Counter
import hashlib
from pathlib import Path

from tableqa.data import digest,read_jsonl
from tableqa.evaluation import quantile
from scripts.run_representation_study import filename,load,save
from scripts.run_accuracy_study import source_hash


def stage_cost(rows,qa=False):
    traces=[entry for row in rows for entry in row['generation_trace']]
    responses=[entry['response'] for entry in traces if entry['response'] is not None]
    budget=sum((entry.get('error') or '').startswith('ContextLimitError:') for entry in traces)
    other=len(traces)-len(responses)-budget
    metrics=[row['metrics']['qa'] if qa else row['metrics'] for row in rows]
    return {'request_attempts':len(traces),'returned_generations':len(responses),
        'pre_generation_budget_rejections':budget,'other_backend_failures':other,
        'generated_input_tokens':sum(r['input_tokens'] for r in responses),
        'generated_output_tokens':sum(r['output_tokens'] for r in responses),
        'complete_generation_token_accounting':other==0,
        'model_call_seconds':sum(r['model_seconds'] for r in metrics)}


def audit(root):
    protocol=load(root/'protocol.json');report=load(root/'report.json');verified=load(root/'verification.json')
    if (verified.get('passed') is not True or verified['report_hash']!=digest(report)
        or protocol['source_hash']!=source_hash()):
        raise ValueError('Independent confirmation not verified against the frozen library')
    samples=read_jsonl(root/'samples.jsonl')
    if digest(samples)!=protocol['samples_hash']:raise ValueError('Frozen samples changed')
    plans=[]
    for i,s in enumerate(samples):
        item=load(root/'plan'/filename(i,s))
        if item['binding']!=digest([protocol,s,'plan']):raise ValueError('Plan binding differs')
        plans.append(item['value'])
    result={'scope':'read-only cost/failure summary after primary verification; no new model calls',
        'report_hash':digest(report),'teacher':stage_cost(plans),'qa':{},'arms':{},
        'plan_executor_seconds':sum(p['metrics']['execute_seconds'] for p in plans),
        'plan_verifier_seconds':sum(p['metrics']['verify_seconds'] for p in plans),
        'latency_scope':'sum of measured plan and QA stage times; excludes loading/warmup; not a new online end-to-end run',
        'model_call_seconds_scope':'backend-call elapsed time incl. tokenization; not isolated CUDA kernel time',
        'shared_teacher_cost_counted_once':True,'test_used':False,'reselection':False}
    for arm in ['baseline','candidate']:
        rows=read_jsonl(root/arm/'predictions.jsonl')
        if len(rows)!=100 or digest(rows)!=report['arms'][arm]['predictions_hash']:
            raise ValueError('Verified predictions changed')
        for i,(s,row) in enumerate(zip(samples,rows)):
            item=load(root/arm/filename(i,s))
            if item['binding']!=digest([protocol,s,arm]) or item['value']!=row:
                raise ValueError('Per-case prediction differs')
        result['qa'][arm]=stage_cost(rows,qa=True)
        seconds=[row['metrics']['total_seconds'] for row in rows]
        result['arms'][arm]={'legal_completed':report['arms'][arm]['legal_completed'],
            'official_correct':sum(report['arms'][arm]['scores']),
            'failures_by_stage':dict(Counter(row.get('failure_stage') or 'ok' for row in rows)),
            'p50_stage_sum_seconds':quantile(seconds,.5),'p95_stage_sum_seconds':quantile(seconds,.95)}
    warm=[load(p) for p in sorted(root.glob('warmup-*.json'))]
    result['warmup']={'calls':len(warm),'input_tokens':sum(r['input_tokens'] for r in warm),
                      'output_tokens':sum(r['output_tokens'] for r in warm)}
    result['auditor_sha256']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    output=root/'cost-and-failure-audit.json'
    if output.exists():raise ValueError('Preserve the previous audit')
    save(output,result)
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,required=True)
    result=audit(p.parse_args().root)
    print({key:result[key] for key in ['teacher','qa','arms']})


if __name__=='__main__':main()
