"""三组真实重放终态后的HiTab官方配对统计；不重新生成或采用候选。"""
import argparse
import json
from pathlib import Path

from tableqa.clustered import paired_accuracy
from tableqa.data import digest
from tableqa.hitab_evaluation import OfficialHiTabScorer
from scripts.run_r2_training_pilot import inputs,attempt_limit

ARMS=('original','all_columns','selected')


def report(root,validation=False):
    def load(path):return json.loads(path.read_text(encoding='utf-8'))
    target=root/'paired-report.json'
    if target.exists():raise ValueError('Preserve previous report')
    terminal=load(root/'terminal.json')
    if terminal.get('phase')!=('hitab_schema_validation_replayed' if validation else 'hitab_schema_three_replayed') or terminal.get('exit_code')!=0:
        raise ValueError('Actual three-arm replay terminal required')
    protocol=load(root/'study-protocol.json');body=dict(protocol);h=body.pop('protocol_hash')
    if digest(body)!=h:raise ValueError('Study identity differs')
    scorer=OfficialHiTabScorer(root/'raw');scorer.verify_sources()
    sources=models=None;scores={};costs={};cases=[]
    arms=('original','selected') if validation else ARMS
    for arm in arms:
        p,ss=inputs(root/arm);v=load(root/arm/'verification.json')
        if validation and (p['method']!='hitab-schema-independent-validation-v1' or any(s['split']!='validation' for s in ss)):
            raise ValueError('Explicit independent validation sources required')
        if p['variant']!=arm or p['proposal_hash']!=protocol['arm_proposals'][arm]:raise ValueError('Wrong arm identity')
        model_identity={k:p[k] for k in ('models','model_files','adapter_identities')}
        if sources is None:sources=ss;models=model_identity
        if sources!=ss or models!=model_identity:raise ValueError('Sources/models differ')
        if v['records_replayed']!=100 or v['proposal_hash']!=p['proposal_hash']:raise ValueError('Full replay required')
        if {f.name for f in (root/arm/'results').glob('*.json')}!={f'{i:03d}.json' for i in range(100)}:
            raise ValueError('Exact coverage required')
        values=[];attempts=responses=prepared=qa_ok=repairs=overflows=0;kept=[];failures={}
        for i,s in enumerate(ss):
            r=load(root/arm/'results'/f'{i:03d}.json');prep,q=r['preparation'],r['prediction']
            if r['sample_hash']!=digest(s) or q['common_preparation_hash']!=digest(prep):raise ValueError('Source/plan binding differs')
            trace=prep['generation_trace']+q['generation_trace'];n=len(trace)
            if n>attempt_limit(p):raise ValueError('Attempt cap exceeded')
            attempts+=n;responses+=sum(e['response'] is not None for e in trace)
            prepared+=prep['status']=='prepared';qa_ok+=q['status']=='ok'
            # prediction.metrics是累计指标，不能再与prep总值相加。
            repairs+=q['metrics']['repairs'];overflows+=q['metrics']['input_context_overflow']
            value=scorer.score(q['answer'],s['reference'],status=q['status']);values.append(value)
            if arm!='original' and prep['operations']:
                op=prep['operations'][0]
                if op['op']!='project':raise ValueError('Missing actual first projection')
                kept.append({'id':s['id'],'retained':len(op['columns']),'original':len(s['table']['headers']),
                    'removed_any':len(op['columns'])<len(s['table']['headers'])})
            failure=q.get('failure') or prep.get('failure')
            if failure:
                code=str(failure.get('code',failure.get('type','unknown')));failures[code]=failures.get(code,0)+1
            cases.append({'arm':arm,'id':s['id'],'table_id':s['table_id'],'score':value,
                'prepared':prep['status']=='prepared','qa_ok':q['status']=='ok','attempts':n})
        group=v['groups']['hitab']
        if (v['recorded_attempts']!=attempts or group['prepared']!=prepared or group['weak_answer_matches']!=sum(values)
                or attempts>p['max_new_calls']):raise ValueError('Replay/report counts differ')
        scores[arm]=values;costs[arm]={'attempts':attempts,'responses':responses,'prepared':prepared,'qa_ok':qa_ok,
            'repairs':repairs,'input_context_overflows':overflows,'failures':failures,
            'first_projections':len(kept),'removed_any':sum(k['removed_any'] for k in kept),'projection_cases':kept}
    scorer.verify_sources()
    pairs=[('original','selected')] if validation else [('original','all_columns'),('all_columns','selected'),('original','selected')]
    paired={a+'_vs_'+b:paired_accuracy(sources,scores[a],scores[b]) for a,b in pairs}
    result={'scope':('new official dev100 independent validation; candidate fixed before outputs; not old confirmation/test' if validation
        else 'new train100/81 tables; long-table-enriched after prior research exclusions; not dev/generalization'),
        'protocol_hash':h,'samples_hash':digest(sources),'official_scorer':scorer.protocol(),
        'accuracy':{a:sum(v)/len(v) for a,v in scores.items()},'paired':paired,'counts':costs,
        'actual_attempts':sum(c['attempts'] for c in costs.values()),'max_attempts':700 if validation else 1100,
        'failure_denominator':100,'intervals':'nominal95%; not adjusted for multiple comparisons',
        'automatic_adoption':False,'training_approved':False,'default_changed':False,
        'local_independent_replay_required':True}
    target.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (root/'paired-cases.jsonl').write_text(''.join(json.dumps(c,ensure_ascii=False)+'\n' for c in cases),encoding='utf-8')
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--validation',action='store_true')
    a=p.parse_args();r=report(a.root,a.validation);print(json.dumps({'accuracy':r['accuracy'],'paired':r['paired'],'actual_attempts':r['actual_attempts']},ensure_ascii=False))
