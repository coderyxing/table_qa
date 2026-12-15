"""三组新train100全部真实重放后统一HiTab官方配对统计；不自动采用。"""
import argparse
import json
from pathlib import Path

from tableqa.clustered import paired_accuracy
from tableqa.data import digest
from tableqa.hitab_evaluation import OfficialHiTabScorer
from scripts.run_r2_training_pilot import inputs

ARMS=('selected','catalog_only','nodes')


def projection_binding_counts(sample, preparation):
    """独立复算保护审计；不得把补入原表列伪装成元数据保护。"""
    binding=preparation.get('projection_binding')
    if binding is None:
        if preparation.get('first_stage_operation_count',0) or preparation.get('operations'):
            raise ValueError('Committed projection is missing its binding')
        return 0,0
    from tableqa.hitab_projection import compile_projection
    requested=preparation['requested_operation_chain']
    if not requested:raise ValueError('Original model projection request missing')
    atomic,expected=compile_projection(sample,requested[0])
    if binding!=expected or not preparation['operations'] or preparation['operations'][0]!=atomic:
        raise ValueError('Requested/effective metadata projection differs')
    return 1,int(bool(binding['automatically_retained_metadata']))


def report(root, *, protected_metadata=False):
    def load(path):return json.loads(path.read_text(encoding='utf-8'))
    target=root/'paired-report.json'
    if target.exists():raise ValueError('Preserve previous node report')
    terminal=load(root/'terminal.json')
    phase='hitab_protected_projection_three_replayed' if protected_metadata else 'hitab_left_node_three_replayed'
    collector_method='hitab-protected-projection-train-study-v1' if protected_metadata else 'hitab-left-node-train-study-v1'
    if terminal.get('phase')!=phase or terminal.get('exit_code')!=0:
        raise ValueError('All three actual run/replay stages must finish')
    protocol=load(root/'study-protocol.json');body=dict(protocol);h=body.pop('protocol_hash')
    if digest(body)!=h or protocol['max_attempts']!=1200:raise ValueError('Frozen study differs')
    if protected_metadata and (protocol.get('method')!='hitab-protected-projection-three-arm-train-v1'
            or not protocol.get('protected_first_projection')):raise ValueError('Wrong protected study identity')
    scorer=OfficialHiTabScorer(root/'raw');scorer.verify_sources()
    sources=models=None;scores={};counts={};cases=[]
    for arm in ARMS:
        p,ss=inputs(root/arm);v=load(root/arm/'verification.json')
        if p['method']!=collector_method or p['variant']!=arm or p['proposal_hash']!=protocol['arm_proposals'][arm]:
            raise ValueError('Wrong node-study identity')
        model_identity={k:p[k] for k in ('models','model_files','adapter_identities')}
        if sources is None:sources=ss;models=model_identity
        if sources!=ss or model_identity!=models or len(ss)!=100 or any(s['split']!='train' for s in ss):
            raise ValueError('Paired train sources or model identities differ')
        if v['records_replayed']!=100 or v['proposal_hash']!=p['proposal_hash']:raise ValueError('Full actual replay required')
        if {f.name for f in (root/arm/'results').glob('*.json')}!={f'{i:03d}.json' for i in range(100)}:
            raise ValueError('Exact100 result coverage required')
        values=[];attempts=responses=prepared=qa_ok=repairs=overflows=node_records=node_steps=pruned=empty_matches=0
        times=0.;tokens={k:0 for k in ('input_tokens','output_tokens')}
        bound_records=auto_retained_records=0
        for i,s in enumerate(ss):
            r=load(root/arm/'results'/f'{i:03d}.json');a,b=r['preparation'],r['prediction']
            if (r['sample_hash']!=digest(s) or b['common_preparation_hash']!=digest(a)
                    or (b['dataset'],b['id'])!=(s['dataset'],s['id'])):raise ValueError('Result source/plan binding differs')
            trace=a['generation_trace']+b['generation_trace']
            if len(trace)>4:raise ValueError('Shared per-question budget exceeded')
            if protected_metadata and arm!='selected':
                bound,automatic=projection_binding_counts(s,a)
                bound_records+=bound;auto_retained_records+=automatic
            attempts+=len(trace);responses+=sum(e['response'] is not None for e in trace)
            prepared+=a['status']=='prepared';qa_ok+=b['status']=='ok'
            repairs+=b['metrics']['repairs'];overflows+=b['metrics']['input_context_overflow']
            value=scorer.score(b['answer'],s['reference'],status=b['status']);values.append(value)
            # QA父指标已经包含准备；这里只求互不重叠的准备与独占QA。
            for m in (a['metrics'],b['metrics']['qa']):
                times+=m['model_seconds']
                for key in tokens:
                    if m.get(key) is None:tokens[key]=None
                    elif tokens[key] is not None:tokens[key]+=m[key]
            node_trace=[step for step in a['trace'] if 'left_node_audit' in step]
            if arm!='nodes' and node_trace:raise ValueError('Node operation leaked into a control')
            node_records+=bool(node_trace);node_steps+=len(node_trace)
            pruned+=any(len(t['after']['row_ids'])<len(t['before']['row_ids']) for t in node_trace)
            messages=b.get('initial_messages')
            empty=bool(messages and json.loads(messages[1]['content']).get('empty_result'))
            empty_matches+=empty and value==1
            cases.append({'arm':arm,'id':s['id'],'table_id':s['table_id'],'score':value,'attempts':len(trace),
                'prepared':a['status']=='prepared','qa_ok':b['status']=='ok','node_steps_committed':len(node_trace),
                'empty_qa_evidence':empty,'empty_evidence_is_not_automatic_semantic_failure':True})
        group=v['groups']['hitab']
        if (v['recorded_attempts']!=attempts or group['prepared']!=prepared or group['weak_answer_matches']!=sum(values)
                or p['max_new_calls']!=400 or attempts>400):raise ValueError('Actual replay totals or cap differ')
        scores[arm]=values;counts[arm]={'attempts':attempts,'responses':responses,'prepared':prepared,'qa_ok':qa_ok,
            'repairs':repairs,'input_context_overflows':overflows,'records_with_committed_nodes':node_records,
            'committed_node_steps':node_steps,'records_with_node_row_reduction':pruned,'empty_evidence_answer_matches':empty_matches,
            'generation_backend_seconds':times,'time_excludes_loading_and_is_not_online_e2e':True,**tokens}
        if protected_metadata:
            counts[arm].update(records_with_committed_projection_binding=bound_records,
                               records_with_automatically_retained_metadata=auto_retained_records)
    scorer.verify_sources()
    paired={a+'_vs_'+b:paired_accuracy(sources,scores[a],scores[b]) for a,b in
        [('selected','catalog_only'),('catalog_only','nodes'),('selected','nodes')]}
    result={'scope':'new train100 feasibility only; no independent/generalization or semantic quality claim',
        'protocol_hash':h,'samples_hash':digest(sources),'official_scorer':scorer.protocol(),
        'accuracy':{a:sum(v)/100 for a,v in scores.items()},'paired':paired,'counts':counts,
        'actual_attempts':sum(c['attempts'] for c in counts.values()),'max_attempts':1200,'failure_denominator':100,
        'intervals':'nominal95%; multiple comparisons unadjusted','default_changed':False,
        'training_approved':False,'automatic_adoption':False,'automatic_expansion':False,'local_independent_replay_required':True}
    if protected_metadata:
        result.update(method=protocol['method'],
            contrast_interpretation='candidate vs selected combines schema/catalog/contract; nodes vs catalog_only assesses node capability')
    target.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (root/'paired-cases.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in cases),encoding='utf-8')
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,required=True)
    r=report(p.parse_args().root);print(json.dumps({'accuracy':r['accuracy'],'paired':r['paired'],'actual_attempts':r['actual_attempts']},ensure_ascii=False))
