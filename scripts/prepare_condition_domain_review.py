"""冻结开发侧新声明消息及旧首候选真实前缀审核表，零模型调用。"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from tableqa.condition_declarations import VERSION, request
from tableqa.contracts import fingerprint, input_row_ids
from tableqa.core import ExecutionError, TableState, run_plan
from tableqa.data import digest
from tableqa.inference import parse


def first_candidate(prediction):
    """仅认attempt首哈希对应的真实响应，不用最终修复结果顶替首计划。"""
    if not prediction.get('attempts'): return None, None
    candidate_hash = prediction['attempts'][0]['candidate_hash']
    for response in prediction.get('responses', []):
        try: operations = parse(response['text']).get('operations')
        except (ValueError, KeyError, TypeError): continue
        if isinstance(operations, list) and digest(operations) == candidate_hash:
            return candidate_hash, operations
    raise ValueError('Missing original first candidate response')


def prefix_review(sample, declaration, prediction):
    """实际逐步执行旧首链，记录匹配条件的输入/输出；不放宽或强行满足条件。"""
    key = (sample['dataset'], sample['id'])
    if any((r['dataset'], r['id']) != key for r in (declaration, prediction)):
        raise ValueError('Source identity mismatch')
    candidate_hash, operations = first_candidate(prediction)
    current = TableState.from_table(sample['table'])
    records, execution_error = [], None
    if operations is not None:
        for index, operation in enumerate(operations):
            before = sorted(input_row_ids(current))
            try:
                result, _ = run_plan(current, [operation], dependency=False, evidence=True)
            except (ExecutionError, KeyError, IndexError, TypeError, ValueError) as exc:
                execution_error = {'operation_index':index, 'error':f'{type(exc).__name__}: {exc}'}
                break
            records.append({'operation_index':index, 'operation':operation,
                            'input_rows':before, 'output_rows':sorted(input_row_ids(result))})
            current = result
    conditions = []
    for condition in declaration.get('conditions', []):
        matches = [r for r in records if fingerprint(r['operation']) == fingerprint(condition['operation'])]
        old = declaration.get('row_domains', {}).get(condition['id'])
        conditions.append({'condition_id':condition['id'], 'quote':condition['quote'],
            'declared_operation':condition['operation'], 'old_declared_rows':old,
            'declaration_unresolved':bool(declaration.get('unresolved')),
            'executed_matches':matches, 'matching_is_semantic_proof':False,
            'old_rows_match_actual_input':any(isinstance(old,list) and set(old) == set(m['input_rows']) for m in matches),
            'old_rows_match_actual_output':any(isinstance(old,list) and set(old) == set(m['output_rows']) for m in matches),
            'review':{'question_binding_valid':None, 'condition_complete_in_context':None,
                      'input_domain_valid':None, 'output_domain_valid':None,
                      'equivalent_plan_possible':None, 'note':''}})
    return {'dataset':key[0], 'id':key[1], 'candidate_hash':candidate_hash,
            'first_candidate_present':operations is not None,
            'executed_steps':len(records), 'execution_error':execution_error,
            'conditions':conditions, 'review_complete':False}


def prepare(samples, declarations, predictions, output):
    """一题一条消息及审核记录；缺失/重复来源直接拒绝。"""
    if output.exists(): raise FileExistsError(output)
    keys = [(s['dataset'],s['id']) for s in samples]
    indexed = []
    for rows in (samples,declarations,predictions):
        mapping = {(r['dataset'],r['id']):r for r in rows}
        if len(mapping) != len(rows) or set(mapping) != set(keys):
            raise ValueError('Unique full source coverage required')
        indexed.append(mapping)
    requests = [request(s) for s in samples]
    reviews = [prefix_review(s, indexed[1][k], indexed[2][k]) for s,k in zip(samples,keys)]
    conditions = [c for r in reviews for c in r['conditions']]
    summary = {'version':VERSION, 'questions':len(samples), 'conditions':len(conditions),
        'first_candidates':sum(r['first_candidate_present'] for r in reviews),
        'first_candidate_execution_errors':sum(r['execution_error'] is not None for r in reviews),
        'condition_match_counts':dict(Counter(str(len(c['executed_matches'])) for c in conditions)),
        'old_rows_match_actual_input':sum(c['old_rows_match_actual_input'] for c in conditions),
        'old_rows_match_actual_output':sum(c['old_rows_match_actual_output'] for c in conditions),
        'new_model_calls':0, 'new_declarations_generated':0, 'human_review_complete':False,
        'configuration_frozen':False, 'request_bundle_hash':digest(requests),
        'prefix_bundle_hash':digest(reviews), 'reference_used_in_messages':False}
    unmatched=Counter()
    for review in reviews:
        for condition in review['conditions']:
            if condition['executed_matches']: continue
            reason=('no_first_candidate' if not review['first_candidate_present'] else
                    'candidate_execution_failed' if review['execution_error'] else
                    'no_exact_match_in_executed_candidate')
            unmatched[reason]+=1
    summary['unmatched_condition_context']=dict(unmatched)
    output.mkdir(parents=True)
    for name, rows in [('requests',requests),('prefix-review',reviews)]:
        (output/f'{name}.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf-8')
    (output/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    page=['# 开发侧条件与真实首候选前缀审核','',
          '未填写的null必须保留。操作同指纹匹配不是题意正确的证明；未匹配也不自动等于漏条件。',
          '先核对引文是否绑定正确列/操作，再核对前置条件、输入范围、输出范围及等价合法解法。',
          '参考答案和私有标注未展示；审核题意完整性不能只看声明本身。新声明尚未生成，本表审计旧声明。','']
    for sample,review in zip(samples,reviews):
        public=request(sample)['messages'][1]['content']
        page.extend([f"## {sample['dataset']} / {sample['id']}",'','公开问题与原表','',
                     '```json',public,'```','','旧声明及真实首候选执行见证（填写review字段）','',
                     '```json',json.dumps(review,ensure_ascii=False,indent=2),'```',''])
    (output/'review.md').write_text('\n'.join(page)+'\n',encoding='utf-8')
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('samples','declarations','predictions','output'):
        parser.add_argument('--'+name,type=Path,required=True)
    args = parser.parse_args()
    def read(path): return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]
    summary = prepare(read(args.samples),read(args.declarations),read(args.predictions),args.output)
    # 保存原始文件SHA与逻辑消息哈希，防止将后续工作区内容冒充本包来源。
    summary['source_sha256'] = {str(p):hashlib.sha256(p.read_bytes()).hexdigest()
                               for p in (args.samples,args.declarations,args.predictions)}
    (args.output/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(summary,ensure_ascii=False))
