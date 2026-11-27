"""原R2与相邻协议的新训练来源配对报告；必须先通过两组真实重放。"""
import argparse
import json
from pathlib import Path

from tableqa.clustered import paired_accuracy
from tableqa.data import digest
from scripts.run_r2_training_pilot import inputs


def report(root, output_name='paired-report.json', candidate_arm='relative'):
    """失败保留100分母，记录实际相邻模式使用量，不自动采用或扩采。"""
    if output_name not in ('paired-report.json','paired-report-v2.json'):
        raise ValueError('Explicit paired report filename required')
    candidate_methods={'relative':'relative-rows-train-pilot-v1','title':'wikitq-page-title-train-pilot-v1'}
    if candidate_arm not in candidate_methods:raise ValueError('Unknown paired candidate')
    proposals={};samples_by_arm={};scores={};counts={};configurations={}
    for arm,expected in [('baseline','r2-real-train-pilot-v1'),(candidate_arm,candidate_methods[candidate_arm])]:
        folder=root/arm
        proposal,samples=inputs(folder)
        verification=json.loads((folder/'verification.json').read_text(encoding='utf-8'))
        # 真实旧验收器成功后才写 records_replayed；它没有 passed 字段。
        # 必须核对覆盖、尝试次数及官方弱筛总计，不能用虚构接口测试放行。
        if (proposal['method']!=expected or verification.get('records_replayed') != len(samples)
                or verification.get('proposal_hash')!=proposal['proposal_hash']):
            raise ValueError('Both real arm verifications must pass before paired scoring')
        proposals[arm]=proposal['proposal_hash'];samples_by_arm[arm]=samples
        configurations[arm]={k:proposal[k] for k in ('models','model_files','adapter_identities','max_new_calls')}
        values=json.loads((folder/'weak-screen/wikitq/official/scores.json').read_text(encoding='utf-8'))['scores']
        if [v['id'] for v in values]!=[s['id'] for s in samples]:
            raise ValueError('Official scores must preserve all source IDs and order')
        scores[arm]=[v['score'] for v in values]
        if any(type(v) not in (int,float) or v not in (0,1) for v in scores[arm]):
            raise ValueError('Official Wiki scores must be binary')
        attempts=returned=relative_questions=prepared=ok=0
        for i,sample in enumerate(samples):
            row=json.loads((folder/'results'/f'{i:03d}.json').read_text(encoding='utf-8'))
            if row['sample_hash']!=digest(sample):raise ValueError('Result source differs')
            p,q=row['preparation'],row['prediction']
            if (p['status']!='prepared' or q['status']!='ok') and scores[arm][i]!=0:
                raise ValueError('Pipeline failures cannot carry successful official scores')
            trace=p['generation_trace']+q['generation_trace']
            if len(trace)>3:raise ValueError('Per-question shared budget exceeded')
            attempts+=len(trace);returned+=sum(e['response'] is not None for e in trace)
            prepared+=p['status']=='prepared';ok+=q['status']=='ok'
            relative_questions+=any(op.get('op')=='Select_key_rows' and op.get('mode')=='relative'
                                    for op in p.get('operation_chain',[]))
        if attempts>300:raise ValueError('Arm scope exceeded')
        group=verification.get('groups',{}).get('wikitq',{})
        if (verification.get('recorded_attempts')!=attempts or group.get('attempted')!=len(samples)
                or group.get('prepared')!=prepared or group.get('weak_answer_matches')!=sum(scores[arm])):
            raise ValueError('Saved verification totals differ from actual results and official scores')
        counts[arm]={'attempted_sources':len(samples),'prepared':prepared,'qa_ok':ok,
                     'model_attempts_including_backend_or_context_failures':attempts,
                     'returned_model_responses':returned,'executed_relative_mode_sources':relative_questions}
    if samples_by_arm['baseline']!=samples_by_arm[candidate_arm]:
        raise ValueError('Paired arms must have byte-equivalent canonical sources and order')
    if configurations['baseline']!=configurations[candidate_arm]:
        raise ValueError('Paired models, adapters, decoding or call caps differ')
    samples=samples_by_arm['baseline']
    score_key=candidate_arm+'_score'
    changes=[{'id':s['id'],'baseline_score':a,score_key:b}
             for s,a,b in zip(samples,scores['baseline'],scores[candidate_arm]) if a!=b]
    result={'scope':'new fixed WikiTQ train100 feasibility; not development or independent confirmation',
        'proposals':proposals,'samples_hash':digest(samples),
        'paired_weak_answer_score':paired_accuracy(samples,scores['baseline'],scores[candidate_arm]),
        'counts':counts,'official_corrected':sum(x[score_key]>x['baseline_score'] for x in changes),
        'official_regressed':sum(x[score_key]<x['baseline_score'] for x in changes),
        'official_score_changes':changes,'semantic_review_completed_here':False,
        'teacher_chain_approved':False,'automatic_adoption':False,'automatic_expansion':False,
        'weight_training_started':False,'default_changed':False}
    target=root/output_name
    if target.exists():raise ValueError('Preserve prior paired report')
    target.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,required=True)
    p.add_argument('--output-name',choices=('paired-report.json','paired-report-v2.json'),default='paired-report.json')
    a=p.parse_args();print(json.dumps(report(a.root.resolve(),a.output_name),ensure_ascii=False))
