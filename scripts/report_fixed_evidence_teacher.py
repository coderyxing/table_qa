"""四集固定证据32B诊断的独立判分；只统计已完成并重放的原开发记录。"""
import argparse
from collections import Counter
from pathlib import Path
import subprocess
import sys

from tableqa.clustered import paired_accuracy, paired_freeform
from tableqa.data import digest, write_jsonl
from tableqa.evaluation import diagnostic_score
from tableqa.hitab_evaluation import OfficialHiTabScorer
from scripts.run_fixed_evidence_teacher import inputs, verify, DATASETS
from scripts.run_fixed_context_qa import load, save, sha, require


def main(workspace, root, output, cache, hitab_official=None):
    require(not output.exists(), 'Preserve previous diagnostic statistics')
    proposal, cases = inputs(root)
    report_path = root/'independent-replay.json'
    original = report_path.read_bytes()
    try:
        verify(root, cache)
        replay = load(report_path)
    finally:
        report_path.write_bytes(original)
    require(replay['records_replayed'] == 400, 'Exact independent replay required')
    source = load(root/'scoring-inputs.json')
    output.mkdir(parents=True)
    reports, diagnostic = {}, []
    for ds in DATASETS:
        selected = [c for c in cases if c['dataset'] == ds]
        samples, baseline = source[ds]['samples'], source[ds]['baseline']
        offset = DATASETS.index(ds)*100
        candidate = [load(root/'results'/f'{offset+i:03d}.json') for i in range(100)]
        require(len(selected) == len(samples) == len(candidate) == len(baseline) == 100, 'Exact score coverage required')
        for sample, case, old, new in zip(samples, selected, baseline, candidate):
            require(sample['id'] == case['id'] == old['id'] == new['id'], 'Paired score order differs')
            require(new['initial_messages'] == old['initial_messages'] and new['case_hash'] == digest(case),
                    'Candidate did not see exactly the original evidence')
        work = output/ds;work.mkdir()
        write_jsonl(work/'samples.jsonl', samples)
        write_jsonl(work/'baseline.jsonl', baseline);write_jsonl(work/'candidate.jsonl', candidate)
        if ds == 'fetaqa':
            # 标准语料BLEU/ROUGE，不能替代人工事实一致性审核。
            paired = paired_freeform(samples, baseline, candidate, repeats=1000, seed=2078)
            a = b = None
        elif ds == 'wikitq':
            official = workspace/'runs/chapter3-representation-dev-20261112/raw'
            vectors = []
            for name in ('baseline', 'candidate'):
                command = [sys.executable, '-X', 'utf8', '-B', '-m', 'scripts.evaluate_wtq_official',
                           str(work/'samples.jsonl'), str(work/(name+'.jsonl')), str(work/(name+'-official')),
                           '--evaluator', str(official/'evaluator.py'), '--tagged', str(official/'tagged/data')]
                process = subprocess.run(command, cwd=root/'source', text=True, encoding='utf-8', capture_output=True)
                (work/(name+'-official.log')).write_text(process.stdout+process.stderr, encoding='utf-8')
                require(process.returncode == 0, 'Official WikiTQ scoring failed')
                values = load(work/(name+'-official')/'scores.json')['scores']
                require([v['id'] for v in values] == [s['id'] for s in samples], 'Official score order differs')
                vectors.append([v['score'] for v in values])
            a, b = vectors
            paired = paired_accuracy(samples, a, b, seed=2078)
        else:
            scorer = OfficialHiTabScorer(hitab_official or workspace/'runs/hitab-extension-20261117/raw') if ds == 'hitab' else None
            vectors = []
            for rows in (baseline, candidate):
                vectors.append([scorer.score(p['answer'], s['reference'], status=p['status']) if scorer else
                                diagnostic_score(p, s) for p, s in zip(rows, samples)])
            a, b = vectors
            paired = paired_accuracy(samples, a, b, seed=2078)
        costs = {}
        for label, rows in [('baseline', baseline), ('candidate', candidate)]:
            values = [p['metrics']['qa'] for p in rows]
            costs[label] = {key: None if any(v[key] is None for v in values) else sum(v[key] for v in values)
                            for key in ('model_calls', 'input_tokens', 'output_tokens', 'model_seconds')}
        changes = Counter()
        for i, (s, old, new) in enumerate(zip(samples, baseline, candidate)):
            changes['answer_changed'] += old['answer'] != new['answer']
            changes['candidate_failed'] += new['status'] != 'ok'
            if a is not None:
                changes['corrected'] += a[i] == 0 and b[i] == 1
                changes['regressed'] += a[i] == 1 and b[i] == 0
            if old['answer'] != new['answer']:
                diagnostic.append({'dataset': ds, 'id': s['id'], 'question': s['question'],
                                   'old_answer': old['answer'], 'new_answer': new['answer'],
                                   'old_score': a[i] if a is not None else None,
                                   'new_score': b[i] if b is not None else None,
                                   'semantic_cause': 'not independently reviewed'})
        reports[ds] = {'paired': paired, 'changes': dict(changes), 'qa_cost': costs,
                       'evidence_unchanged': True, 'default_changed': False, 'training_approved': False,
                       'interpretation': 'native32B vs task-adapted3B; evidence fixed; size and adaptation confounded',
                       'human_factuality_verified': False, 'independent_confirmation': False}
        save(work/'report.json', reports[ds]);print(ds, reports[ds], flush=True)
    save(output/'paired-answer-diagnostic.json', diagnostic)
    save(output/'report.json', {'groups': reports, 'proposal_hash': proposal['proposal_hash'],
                               'new_model_calls_in_statistics': 0, 'confirmation_used': False, 'test_used': False,
                               'statistics_source_sha256': sha(Path(__file__))})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('workspace', 'root', 'output', 'tokenizer-cache'):
        parser.add_argument('--'+name, type=Path, required=True)
    parser.add_argument('--hitab-official', type=Path)
    args = parser.parse_args()
    main(args.workspace.resolve(), args.root.resolve(), args.output.resolve(), args.tokenizer_cache.resolve(),
         args.hitab_official.resolve() if args.hitab_official else None)
