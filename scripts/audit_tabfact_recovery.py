"""Freeze remaining recovery calls and verify the full matched TabFact development set."""
import argparse
import json
from collections import Counter
from pathlib import Path

from scripts.run_accuracy_study import cfg
from scripts.run_literature_development import study_inputs
from scripts.run_selected_representation import answer_selected
from tableqa.data import digest, read_jsonl, write_jsonl
from tableqa.evaluation import diagnostic_score, paired_bootstrap
from tableqa.failure_readout import recover
from tableqa.models import ReplayModel
from tableqa.representation import restored_rows


ROOT = Path('runs/literature-development-20261210')
SOURCE = Path('runs/qa-7b-matched-scope-20261203/tabfact')
RUN = Path('runs/accuracy-qa-scale-4096-20261115/final-verified')
POLICY = Path('configs/retained_method_20261123.json')


def prefix_view(sample, plan):
    """Reconstruct the scope immediately before a terminal selection, without widening filters."""
    ops = plan['operations']
    if (plan['status'] != 'prepared' or len(ops) < 2 or ops[-1] != {'op':'abstract'}
            or ops[-2]['op'] != 'select'):
        return None
    before = dict(plan, operations=ops[:-2] + [ops[-1]])
    selected = restored_rows(sample, plan)
    rows = restored_rows(sample, before)
    if not selected or len(rows) <= len(selected):
        return None
    by_id = {r['row_id']: r for r in rows}
    if len(by_id) != len(rows) or any(by_id.get(r['row_id']) != r for r in selected):
        raise ValueError('Selection changed source identity')
    return {'id':sample['id'], 'plan':digest(plan), 'removed':ops[-2],
            'input_ids':list(by_id), 'selected_ids':[r['row_id'] for r in selected],
            'prefix_hash':digest(rows), 'grouped':any(o['op']=='group_aggregate' for o in ops)}


def freeze(out):
    samples = read_jsonl(SOURCE/'evaluation-samples.jsonl')
    plans = read_jsonl(SOURCE/'fixed-preparations.jsonl')
    baseline = read_jsonl(RUN/'pipeline/tabfact/development/selected/predictions.jsonl')
    direct = read_jsonl(RUN/'tabfact/development/checkpoint-256/predictions.jsonl')
    policy = json.loads(POLICY.read_text(encoding='utf8'))
    short = ROOT/'inputs/tabfact'
    pilot = {s['id']:(s,p) for s,p in zip(read_jsonl(short/'samples.jsonl'),
                                         read_jsonl(short/'preparations.jsonl'), strict=True)}
    if len(samples) != 100 or len(set(s['id'] for s in samples)) != 100 or len(pilot) != 8:
        raise ValueError('Unexpected sample count')
    pending, prefixes, reused, counts = [], [], [], Counter()
    old, raw = [], []
    for s,p,b,r in zip(samples,plans,baseline,direct,strict=True):
        if (s['split'] != 'validation' or any(x['dataset'] != 'tabfact' or x['id'] != s['id']
                for x in (p,b,r)) or digest(p) != b['common_preparation_hash']):
            raise ValueError('Source mismatch')
        replay = answer_selected(s,p,ReplayModel([{'answer':1}]),cfg(),policy)
        if replay['initial_messages'] != b['initial_messages'] or replay['status'] != b['status']:
            raise ValueError('Archived QA protocol differs')
        if p['status'] == 'failed':
            if b['generation_trace'] or replay['failure_stage'] != 'preparation':
                raise ValueError('Not a preparation failure')
            slim = {k:p[k] for k in ('dataset','id','status','operations','metrics','failure')}
            if s['id'] in pilot:
                if pilot[s['id']] != (s,slim):
                    raise ValueError('Pilot and original failed plan differ')
                reused.append(s['id'])
            else:
                pending.append((s,slim,dict(b, common_preparation_hash=digest(slim),
                                             failure_stage='preparation')))
            group = 'failed'
        else:
            group = 'empty' if json.loads(b['initial_messages'][1]['content'])['empty_result'] else 'nonempty'
            view = prefix_view(s,p)
            if view:
                prefixes.append(view)
        old.append(diagnostic_score(b,s))
        raw.append(diagnostic_score(r,s))
        counts[(group,int(old[-1]),int(raw[-1]))] += 1
    if len(reused) != 1 or len(pending) != 3:
        raise ValueError('Recovery partition changed')
    sub = out/'inputs/tabfact'
    sub.mkdir(parents=True, exist_ok=False)
    ss, pp, bb = map(list,zip(*pending))
    write_jsonl(sub/'samples.jsonl', ss)
    write_jsonl(sub/'preparations.jsonl', pp)
    (sub/'scopes.json').write_text('{}')
    (sub.parent/'manifest.json').write_text(json.dumps({'tabfact':digest([ss,pp,{}])}))
    write_jsonl(out/'gpu-tabfact/predictions.jsonl', [{'baseline':b} for b in bb])
    write_jsonl(out/'selection-witnesses.jsonl', prefixes)
    report = dict(parent=digest([samples,plans,baseline,direct]), n=len(samples), original=sum(old),
                  direct=sum(raw), direct_minus_original=paired_bootstrap(old,raw),
                  outcomes=[list(k)+[v] for k,v in sorted(counts.items())], pilot=reused,
                  pending=[s['id'] for s in ss], reduced=len(prefixes),
                  grouped=sum(v['grouped'] for v in prefixes))
    (out/'audit.json').write_text(json.dumps(report,indent=2))
    return report


def export_counted(out, audit):
    """Bind the historical 100 predictions, including the four failed preparations."""
    samples = read_jsonl(SOURCE/'evaluation-samples.jsonl')
    plans = read_jsonl(SOURCE/'fixed-preparations.jsonl')
    base = read_jsonl(RUN/'pipeline/tabfact/development/selected/predictions.jsonl')
    direct = read_jsonl(RUN/'tabfact/development/checkpoint-256/predictions.jsonl')
    if digest([samples,plans,base,direct]) != audit['parent']:
        raise ValueError('Archived inputs differ from the audited development set')
    sub = out/'inputs/tabfact'
    sub.mkdir(parents=True,exist_ok=False)
    write_jsonl(sub/'samples.jsonl', samples)
    write_jsonl(sub/'preparations.jsonl', plans)
    (sub/'scopes.json').write_text('{}')
    (sub.parent/'manifest.json').write_text(json.dumps({'tabfact':digest([samples,plans,{}])}))
    write_jsonl(out/'gpu-tabfact/predictions.jsonl', [
        {'baseline':dict(b,failure_stage='preparation' if p['status']=='failed' else None)}
        for b,p in zip(base,plans,strict=True)])


def verify(out, archive):
    audit = json.loads((out/'audit.json').read_text())
    samples = read_jsonl(SOURCE/'evaluation-samples.jsonl')
    plans = read_jsonl(SOURCE/'fixed-preparations.jsonl')
    base = read_jsonl(RUN/'pipeline/tabfact/development/selected/predictions.jsonl')
    direct = read_jsonl(RUN/'tabfact/development/checkpoint-256/predictions.jsonl')
    if digest([samples,plans,base,direct]) != audit['parent']:
        raise ValueError('Parent changed')
    policy = json.loads(POLICY.read_text(encoding='utf8'))
    responses = {}
    for path,inputs,key in [(archive/'tabfact',ROOT/'inputs','pilot'),
                            (archive/'extra/result',out/'inputs','pending')]:
        ss, pp, _ = study_inputs(inputs,'tabfact')
        parent = {s['id']:(s,p) for s,p in zip(ss,pp,strict=True)}
        report = json.loads((path/'report.json').read_text())
        if report['adapter'] != policy['qa_adapter_hashes']['tabfact'] or report['n'] != len(ss):
            raise ValueError('Wrong adapter or denominator')
        saved = read_jsonl(path/'responses.jsonl')
        if [r['result']['id'] for r in saved] != audit[key] or len(saved) != report['attempted']:
            raise ValueError('Unexpected response partition')
        for item in saved:
            result = item['result']
            uid = result['id']
            s,p = parent[uid]
            i = next(i for i,x in enumerate(samples) if x['id']==uid)
            if (uid in responses or s != samples[i] or p != {k:plans[i][k] for k in p}
                    or result['failed_plan'] != digest(p) or p['status'] != 'failed'):
                raise ValueError('Recovery source mismatch')
            expected = recover(s,p,ReplayModel([{'answer':1}]),cfg())
            if expected['initial_messages'] != result['initial_messages']:
                raise ValueError('Prompt mismatch')
            trace = result['generation_trace']
            if (not trace or trace[0]['messages'] != expected['initial_messages']
                    or len(trace) > 1 + cfg().max_repairs - p['metrics']['repairs']):
                raise ValueError('Invalid QA trace or repair budget')
            if result['status'] == 'ok':
                response = trace[-1]['response']
                if (not trace[-1]['accepted'] or response['backend'] != 'local'
                        or response['cache_hit'] or not 0 < response['input_tokens'] <= 3584
                        or json.loads(response['text']) != {'answer':result['answer']}
                        or type(result['answer']) is not int or result['answer'] not in (0,1)):
                    raise ValueError('Answer does not match model output')
            elif result['status'] != 'failed' or result['answer'] is not None:
                raise ValueError('Unknown response status')
            responses[uid] = result
    if set(responses) != {p['id'] for p in plans if p['status']=='failed'}:
        raise ValueError('Missing recovery')
    def scores(records):
        return [diagnostic_score(r,s) for r,s in zip(records,samples,strict=True)]
    old, raw = scores(base), scores(direct)
    new = scores([responses.get(b['id'],b) for b in base])
    return dict(n=len(new), original=sum(old), direct=sum(raw), recovery=sum(new),
                vs_original=paired_bootstrap(old,new), vs_direct=paired_bootstrap(raw,new),
                responses_hash=digest(responses))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('output',type=Path)
    parser.add_argument('--verify',type=Path)
    parser.add_argument('--export-counted',type=Path)
    args = parser.parse_args()
    if args.export_counted:
        export_counted(args.export_counted,json.loads((args.output/'audit.json').read_text()))
    else:
        print(verify(args.output,args.verify) if args.verify else freeze(args.output))
