"""Reconstruct retained recovery arms and compute table-clustered intervals."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.run_accuracy_study import score
from scripts.run_failure_readout import load_cases
from tableqa.clustered import paired_accuracy, paired_freeform
from tableqa.data import digest, read_jsonl, write_jsonl
from tableqa.evaluation import diagnostic_score
from tableqa.hitab_evaluation import OfficialHiTabScorer


def verify(root, ds):
    audit = json.loads((root/'transfer-input-audit.json').read_text(encoding='utf8'))[ds]
    cases = load_cases(root, ds)
    report = json.loads((root/ds/'report.json').read_text(encoding='utf8'))
    records = read_jsonl(root/ds/'responses.jsonl')
    if (report['cases_hash'] != digest(cases) or report['adapter'] != audit['adapter']
            or len(cases) != report['n'] or report['trigger'] != 'failed'
            or len(records) != report['attempted']):
        raise ValueError('Transfer input mismatch')
    changed = {}
    for item in records:
        row = item['result']
        uid = row['id']
        if uid in changed or digest(row['initial_messages']) != audit['prompt_hashes'][uid]:
            raise ValueError('Repeated or altered prompt')
        if row['status'] == 'ok':
            last = row['generation_trace'][-1]
            if not last['accepted'] or json.loads(last['response']['text']) != {'answer':row['answer']}:
                raise ValueError('Answer differs from accepted generation')
        changed[uid] = row
    if set(changed) != set(audit['prompt_hashes']):
        raise ValueError('Incomplete trigger coverage')
    for s,p,b in cases:
        if (p['status']=='failed') != (s['id'] in changed):
            raise ValueError('Trigger changed')
        if p['status']=='failed' and changed[s['id']]['failed_plan'] != digest(p):
            raise ValueError('Wrong failed plan')
    samples, _, base = map(list, zip(*cases))
    candidate = [changed.get(b['id'],b) for b in base]
    official = root/'inputs'/ds/'official'
    if ds == 'fetaqa':
        result = paired_freeform(samples,base,candidate)
        for metric, values in result['metrics'].items():
            for arm,key in [('baseline','a'),('candidate','b')]:
                if abs(report['scores'][arm][metric]-values[key]) > 1e-9:
                    raise ValueError('Freeform score mismatch')
        return result
    if ds == 'wikitq':
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            write_jsonl(folder/'samples.jsonl',samples)
            def evaluate(rows, arm):
                write_jsonl(folder/arm/'predictions.jsonl',rows)
                return score(folder,arm,samples,official)[2]
            a,b = evaluate(base,'baseline'),evaluate(candidate,'candidate')
    else:
        metric = diagnostic_score
        if ds == 'hitab':
            scorer = OfficialHiTabScorer(official)
            def metric(row,sample):
                return scorer.score(row['answer'],sample['reference'],status=row['status'])
        a,b = [[metric(r,s) for r,s in zip(rows,samples,strict=True)] for rows in (base,candidate)]
    if [sum(a),sum(b)] != [report['scores'][k+'_correct'] for k in ('baseline','candidate')]:
        raise ValueError('Accuracy mismatch')
    return paired_accuracy(samples,a,b)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('root',type=Path)
    args = parser.parse_args()
    for dataset in ('wikitq','tabfact','hitab','fetaqa'):
        result = verify(args.root,dataset)
        (args.root/dataset/'clustered.json').write_text(json.dumps(result,indent=2),encoding='utf8')
        print(dataset,result,flush=True)
