"""五配置训练侧同来源对照；真实重放完成后才允许统计，失败保留。"""
import argparse
import json
from pathlib import Path

from scripts.run_r2_training_pilot import inputs
from tableqa.clustered import paired_accuracy
from tableqa.data import digest
from tableqa.evaluation import diagnostic_score
from tableqa.tabfact_reflexion import VARIANTS


def report(root):
    target=root/'paired-report.json'
    if target.exists():raise ValueError('Preserve prior strategy report')
    sources=None;models=None;values={};costs={}
    for arm in VARIANTS:
        proposal,samples=inputs(root/arm)
        if proposal['method']!='tabfact-reflexion-fewshot-train-pilot-v1' or proposal['variant']!=arm:
            raise ValueError('Wrong strategy arm')
        identity={k:proposal[k] for k in ('models','model_files','adapter_identities')}
        if sources is None:sources=samples;models=identity
        if samples!=sources or identity!=models:raise ValueError('Sources/models differ')
        verification=json.loads((root/arm/'verification.json').read_text())
        if verification.get('records_replayed')!=100 or verification.get('proposal_hash')!=proposal['proposal_hash']:
            raise ValueError('Real100 replay required')
        scores=[];attempts=prepared=qa_ok=reviews=0
        for i,s in enumerate(samples):
            r=json.loads((root/arm/'results'/f'{i:03d}.json').read_text());p,q=r['preparation'],r['prediction']
            if r['sample_hash']!=digest(s):raise ValueError('Wrong source')
            n=len(p['generation_trace'])+len(q['generation_trace'])
            if n>proposal['max_repairs_per_question']+2:raise ValueError('Per-source cap exceeded')
            attempts+=n;prepared+=p['status']=='prepared';qa_ok+=q['status']=='ok'
            reviews+=p['strategy_reflection']['calls'];scores.append(diagnostic_score(q,s))
        group=verification['groups']['tabfact']
        if (verification['recorded_attempts']!=attempts or group['prepared']!=prepared
                or group['weak_answer_matches']!=sum(scores) or attempts>proposal['max_new_calls']):
            raise ValueError('Verification/result totals differ')
        values[arm]=scores;costs[arm]={'attempts':attempts,'prepared':prepared,'qa_ok':qa_ok,'reviews':reviews}
    pairs={f'{a}_vs_{b}':paired_accuracy(sources,values[a],values[b]) for a,b in
           [('baseline','budget2'),('baseline','fewshot'),('budget2','reflection'),('reflection','both'),('baseline','both')]}
    result={'scope':'fixed train100; all sources seen by QA4096; not generalization',
        'accuracy':{a:sum(v)/100 for a,v in values.items()},'paired':pairs,'counts':costs,
        'actual_attempts':sum(c['attempts'] for c in costs.values()),'cap':1800,
        'equal_call_caps_not_equal_actual_cost':True,'automatic_adoption':False,
        'automatic_expansion':False,'training_approved':False,'default_changed':False}
    target.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True)
    print(json.dumps(report(p.parse_args().root),ensure_ascii=False))
