"""按预登记五策略校准同首候选；AI标签仅诊断，完整失败分母不删。"""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path

from scripts.prepare_condition_domain_review import first_candidate
from tableqa.condition_declarations import request
from tableqa.condition_domains import run_domain_contracted_block
from tableqa.contracts import ContractError, ObligationTracker, run_contracted_block
from tableqa.core import ExecutionError, TableState, run_plan
from tableqa.data import digest

POLICIES=('execution_only','conditions_if_resolved','input_if_resolved',
          'input_output_if_resolved','declaration_required')


def decide(sample, operations, declaration, policy):
    """只依公开输入/声明决策；合法性标签不进入此函数。"""
    if policy not in POLICIES:raise ValueError('Unregistered policy')
    result={'accepted':False,'guard_attempted':False,'reason':None,'error':None}
    if operations is None:return {**result,'reason':'no_first_candidate'}
    eligible=(declaration['status']=='parsed' and
              declaration['declaration'].get('hard_check_eligible') is True)
    if policy=='declaration_required' and not eligible:
        return {**result,'reason':'declaration_unavailable'}
    state=TableState.from_table(sample['table'])
    try:
        if policy=='execution_only' or not eligible:
            final,_=run_plan(state,operations,dependency=False,evidence=True)
        else:
            result['guard_attempted']=True
            body=declaration['declaration']
            tracker=ObligationTracker.from_question(sample['question'],body['conditions'])
            if policy in ('input_output_if_resolved','declaration_required'):
                final,tracker,_=run_domain_contracted_block(state,operations,tracker,
                    declarations=body['domains'],source_row_ids=frozenset(state.row_ids))
            else:
                domains=({d['condition_id']:set(d['input_rows']) for d in body['domains']
                          if d['input_rows'] is not None} if policy=='input_if_resolved' else None)
                final,tracker,_=run_contracted_block(state,operations,tracker,row_domains=domains)
            if tracker.report()['pending_ids']:raise ContractError('Plan ends with pending declared conditions')
        if not final.answered:raise ExecutionError('First candidate has no terminal answer')
        result.update(accepted=True,reason='accepted_with_guard' if result['guard_attempted'] else 'accepted_without_semantic_guard')
    except ContractError as exc:
        result.update(reason='condition_or_domain_rejection',error=str(exc))
    except (ExecutionError,KeyError,IndexError,TypeError,ValueError) as exc:
        result.update(reason='execution_failure',error=f'{type(exc).__name__}: {exc}')
    return result


def summarize(cases,policy):
    """统计所有有首候选的审核分母；声明不可用不从分母剔除。"""
    cohort=[c for c in cases if c['candidate_hash'] is not None]
    if any(type(c['legal']) is not bool for c in cohort):raise ValueError('Complete boolean review coverage required')
    legal=[c for c in cohort if c['legal']];illegal=[c for c in cohort if not c['legal']]
    fr=sum(not c['decisions'][policy]['accepted'] for c in legal)
    fa=sum(c['decisions'][policy]['accepted'] for c in illegal)
    return {'configuration':policy,'total_questions':len(cases),'first_candidates':len(cohort),
        'no_first_candidate':len(cases)-len(cohort),'legal_candidates':len(legal),'illegal_candidates':len(illegal),
        'false_rejected':fr,'false_allowed':fa,'false_reject_rate':fr/len(legal) if legal else None,
        'false_allow_rate':fa/len(illegal) if illegal else None,
        'guard_attempted_candidates':sum(c['decisions'][policy]['guard_attempted'] for c in cohort),
        'accepted_without_semantic_guard':sum(c['decisions'][policy]['reason']=='accepted_without_semantic_guard' for c in cohort),
        'decision_reasons':dict(Counter(c['decisions'][policy]['reason'] for c in cases))}


def run(workspace,output):
    if output.exists():raise FileExistsError(output)
    registration=workspace/'runs/p0-calibration-registration-20261201.json'
    spec=workspace/'docs/p0-declaration-calibration-protocol-20261201.md'
    registered=json.loads(registration.read_text(encoding='utf-8'))
    if registered['policies']!=list(POLICIES) or hashlib.sha256(spec.read_bytes()).hexdigest()!=registered['spec_sha256']:
        raise ValueError('Pre-registered policies changed')
    execution=workspace/'runs/p0-condition-declarations-execution-20261201'
    proof=json.loads((execution/'local-independent-replay.json').read_text(encoding='utf-8'))
    original=execution/'final-verified'
    manifest=json.loads((original/'archive-manifest.json').read_text(encoding='utf-8'))['files']
    for name,expected in manifest.items():
        if hashlib.sha256((original/name).read_bytes()).hexdigest()!=expected:raise ValueError('Original SHA changed: '+name)
    protocol=json.loads((original/'protocol.json').read_text(encoding='utf-8'))
    if protocol['protocol_hash']!=registered['declaration_protocol_hash'] or proof['records_independently_replayed']!=60:
        raise ValueError('Actual frozen study/replay differs')
    reparsed=workspace/'runs/p0-condition-declarations-reparsed-20261201'
    rows=json.loads((reparsed/'records.json').read_text(encoding='utf-8'))
    info=json.loads((reparsed/'summary.json').read_text(encoding='utf-8'))
    if digest(rows)!=info['records_hash'] or info['original_archive_sha256']!=proof['archive_sha256']:
        raise ValueError('Reparsed records differ')
    samples=json.loads((original/'samples.json').read_text(encoding='utf-8'))
    review_root=workspace/'runs/thesis-20261111-acceptance/chapter3-review'
    def read(path):return [json.loads(s) for s in path.read_text(encoding='utf-8').splitlines() if s.strip()]
    predictions=read(review_root/'raw/dynamic.jsonl');reviews=read(review_root/'review-final-ai.jsonl')
    indexed={(p['dataset'],p['id']):p for p in predictions}
    labels={(r['dataset'],r['id'],r['candidate_hash']):r for r in reviews}
    if len(indexed)!=len(predictions) or len(labels)!=len(reviews) or len(rows)!=60 or len(samples)!=60:
        raise ValueError('Duplicate or incomplete source records')
    if set(indexed)!={(s['dataset'],s['id']) for s in samples}:raise ValueError('Source cohort changed')
    cases=[]
    for i,(sample,row) in enumerate(zip(samples,rows)):
        if row['binding']!=request(sample)['binding']:raise ValueError('Public source binding changed')
        path=original/'results'/f'{i:02d}.json'
        if hashlib.sha256(path.read_bytes()).hexdigest()!=row['original_record_sha256']:
            raise ValueError('Reparse origin changed')
        candidate_hash,operations=first_candidate(indexed[(sample['dataset'],sample['id'])])
        label=labels.get((sample['dataset'],sample['id'],candidate_hash)) if candidate_hash else None
        if candidate_hash and (label is None or label.get('reviewer_type')!='AI' or type(label.get('legal')) is not bool):
            raise ValueError('Missing original AI review')
        domains=row.get('declaration',{}).get('domains',[])
        case={'dataset':sample['dataset'],'id':sample['id'],'candidate_hash':candidate_hash,
              'legal':label['legal'] if label else None,'declaration_status':row['status'],
              'declaration_unresolved':row.get('declaration',{}).get('unresolved'),
              'declared_input_sides':sum(d['input_rows'] is not None for d in domains),
              'declared_output_sides':sum(d['output_rows'] is not None for d in domains),
              'decisions':{p:decide(sample,operations,row,p) for p in POLICIES}}
        cases.append(case)
    points=[summarize(cases,p) for p in POLICIES]
    if any((p['total_questions'],p['first_candidates'],p['legal_candidates'],p['illegal_candidates'])!=(60,51,20,31) for p in points):
        raise ValueError('Fixed 60/51/20/31 denominators changed')
    originals=[json.loads((original/'results'/f'{i:02d}.json').read_text(encoding='utf-8')) for i in range(60)]
    returned=[r['response'] for r in originals if 'response' in r]
    cost={'attempts':59,'returned':len(returned),'scope':'shared declaration extraction; excludes model loading',
          'elapsed_seconds':sum(r['elapsed_seconds'] for r in originals)}
    for name in ('input_tokens','output_tokens'):
        cost[name]=sum(r[name] for r in returned) if all(type(r.get(name)) is int for r in returned) else None
    sources=[registration,spec,reparsed/'records.json',reparsed/'summary.json',execution/'local-independent-replay.json',
             review_root/'raw/dynamic.jsonl',review_root/'review-final-ai.jsonl']
    sources += [workspace/n for n in ('tableqa/core.py','tableqa/contracts.py','tableqa/condition_domains.py',
        'tableqa/condition_declarations.py','scripts/calibrate_condition_declarations.py','scripts/prepare_condition_domain_review.py')]
    report={'points':points,'shared_declaration_cost':cost,'declaration_status_counts':info['status_counts'],
        'new_model_calls':0,'review_type':'historical AI; not human','production_configuration_frozen':False,
        'accuracy_improvement_proven':False,'continuous_threshold_sweep':False,'cases_hash':digest(cases),
        'source_sha256':{str(p.relative_to(workspace)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}}
    output.mkdir(parents=True)
    for name,value in [('report',report),('cases',cases)]:
        (output/f'{name}.json').write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    with (output/'points.csv').open('w',encoding='utf-8-sig',newline='') as stream:
        columns=[k for k in points[0] if k!='decision_reasons']
        writer=csv.DictWriter(stream,fieldnames=columns,extrasaction='ignore');writer.writeheader();writer.writerows(points)
    page=['# 新声明五策略同首候选校准','',
        '原开发60题；51首候选，AI合法20、非法31，另9无首候选。不是人工效度或新问答准确率。',
        '同一当前执行器；不应把结果直接接在旧85%/40%/35%之后当连续改进。未覆盖时的接受没有语义保证。','',
        '|策略|误拒/20|错误放行/31|尝试条件规则/51|无语义规则接受|', '|---|---:|---:|---:|---:|']
    page += [f"|{p['configuration']}|{p['false_rejected']} ({p['false_reject_rate']:.2%})|{p['false_allowed']} ({p['false_allow_rate']:.2%})|{p['guard_attempted_candidates']}|{p['accepted_without_semantic_guard']}|" for p in points]
    page+=['','声明成本为各策略共享，详JSON；未解析/失败和9无候选保留，不从分母剔除。',
           '声明语义审核、等价解法识别及正式规则冻结仍未完成。']
    (output/'report.md').write_text('\n'.join(page)+'\n',encoding='utf-8')
    print(json.dumps({'points':points,'cost':cost},ensure_ascii=False))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();run(Path(__file__).resolve().parents[1],args.output)
