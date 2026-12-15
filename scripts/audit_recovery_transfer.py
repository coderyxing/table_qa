"""Check historical validation inputs before any retrospective recovery experiment."""
from collections import Counter
import json
from pathlib import Path

from scripts.run_literature_development import FIXTURE, cfg
from scripts.run_selected_representation import answer_selected
from tableqa.data import digest, read_jsonl, table_fingerprint, write_jsonl
from tableqa.failure_readout import recover
from tableqa.models import ReplayModel


ROOT = Path('runs/literature-development-20261210')
HISTORY = {
    'wikitq': ('independent-confirmation-v2-20261117/final-verified/wikitq', 'R2/plan'),
    'tabfact': ('independent-confirmation-v2-20261117/final-verified/tabfact', 'R2/plan'),
    'hitab': ('hitab-independent-confirmation-20261118/final-verified', 'plan'),
    'fetaqa': ('fetaqa-independent-confirmation-20261117/final-verified', 'R2/plan'),
}


def audit(ds, export=None):
    directory, variant = HISTORY[ds]
    parent = Path('runs') / directory
    samples = read_jsonl(parent/'samples.jsonl')
    arm = {'hitab':'candidate','tabfact':'selected'}.get(ds,'base')
    preds = read_jsonl(parent/arm/'predictions.jsonl')
    plans = [json.loads(p.read_text(encoding='utf8'))['value' if ds == 'hitab' else 'preparation']
             for p in sorted((parent/variant).rglob('*.json'))]
    dev = read_jsonl(Path('runs/qa-7b-matched-scope-20261203/tabfact/evaluation-samples.jsonl')
                     if ds == 'tabfact' else ROOT/'inputs'/ds/'samples.jsonl')
    policy = json.loads(Path('configs/retained_method_20261123.json').read_text(encoding='utf8'))
    def load(path):
        return json.loads(path.read_text(encoding='utf8'))
    protocol = load(parent/'protocol.json')
    config = protocol if ds=='hitab' else protocol['arms'][arm]
    if (config['adapter_identity'] != policy['qa_adapter_hashes'][ds]
            or protocol['samples_hash'] != digest(samples)):
        raise ValueError('Adapter or samples mismatch: '+ds)
    if ds=='hitab':
        q = load(parent/'question-freeze.json')
        if (not q['passed'] or q['train_overlap'] or q['development_confirmation_overlap']
                or q['samples_hashes']['confirmation'] != digest(samples)):
            raise ValueError('HiTab isolation')
    else:
        frozen = Path('runs/confirmation-questions-20261117/frozen-questions')
        q = load(frozen/'independent-isolation.json')
        rec = q['datasets'][ds]
        if (not q['passed'] or rec['train_or_prior_table_id_overlap'] or rec['train_or_prior_fingerprint_overlap']
                or digest(load(frozen/'isolation-audit.json')) != protocol['question_isolation_hash']
                or samples != read_jsonl(frozen/ds/'samples.jsonl')):
            raise ValueError('Isolation mismatch: '+ds)
    if len(samples) != 100 or len({s['id'] for s in samples}) != 100:
        raise ValueError('Unexpected historical cohort')
    for key in (lambda s:s['table_id'], lambda s:table_fingerprint(s['table'])):
        if set(map(key,dev)) & set(map(key,samples)):
            raise ValueError('Historical and development tables overlap')
    failures, drift, prompts = Counter(), [], {}
    for s,p,b in zip(samples,plans,preds,strict=True):
        if (s['split'] != 'validation' or any(r['dataset'] != ds or r['id'] != s['id'] for r in (p,b))
                or b['common_preparation_hash'] != digest(p)):
            raise ValueError('Historical binding mismatch')
        stub = ReplayModel([{'answer':FIXTURE[ds]}])
        if p['status'] == 'failed':
            if b['status'] != 'failed' or b['generation_trace']:
                raise ValueError('Unexpected QA attempt')
            trial = recover(s,p,stub,cfg())
            if trial['status'] != 'ok':
                raise ValueError(trial['failure'])
            prompts[s['id']] = digest(trial['initial_messages'])
            failures[p['failure']['type']] += 1
        else:
            trial = answer_selected(s,p,stub,cfg(),policy)
            if trial['status'] != 'ok' or trial['initial_messages'] != b['initial_messages']:
                drift.append(s['id'])
    if export is not None:
        if drift:
            raise ValueError('Prompt drift')
        sub = export/'inputs'/ds
        sub.mkdir(parents=True,exist_ok=False)
        write_jsonl(sub/'samples.jsonl', samples)
        write_jsonl(sub/'preparations.jsonl', plans)
        (sub/'scopes.json').write_text('{}')
        path = export/('wiki-retry-20261211/result' if ds=='wikitq' else 'gpu-'+ds)
        write_jsonl(path/'predictions.jsonl',[{'baseline':dict(b,failure_stage='preparation'
            if p['status']=='failed' else None)} for p,b in zip(plans,preds)])
        if ds=='wikitq':
            write_jsonl(path/'teacher-plans.jsonl',[{'baseline':p} for p in plans])
    return dict(parent_hash=digest([samples,plans,preds]), variant=variant,arm=arm,
                bundle=digest([samples,plans,{}]),adapter=config['adapter_identity'],
                tables=len({s['table_id'] for s in samples}), n=len(samples),
                preparation_failures=failures, prompt_hashes=prompts, changed_inputs=drift)


if __name__ == '__main__':
    dest = ROOT/'transfer-retained'
    output = {ds:audit(ds,dest) for ds in HISTORY}
    (dest/'inputs/manifest.json').write_text(json.dumps({ds:r['bundle'] for ds,r in output.items()}))
    with (dest/'transfer-input-audit.json').open('x',encoding='utf8') as stream:
        json.dump(output,stream,indent=2)
    for ds,r in output.items():
        print(ds,r['tables'],r['preparation_failures'],len(r['changed_inputs']))
