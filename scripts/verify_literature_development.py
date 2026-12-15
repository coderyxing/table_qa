"""Verify completed literature-development results without generating new answers."""

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.run_literature_development import DATASETS, study_inputs, summarize
from scripts.run_selected_representation import answer_selected, prepare_selected
from scripts.verify_representation_study import Recorded, metric_equal, stable_equal, trace_equal
from scripts.run_accuracy_study import cfg
from tableqa.data import digest, read_jsonl
from tableqa.evidence_scope import ComparisonScope
from tableqa.paper_candidates import answer_candidate, plan_wikitq


ARMS = ('baseline', 'candidate')


def verify(inputs, results, output, dataset, policy, qa_tokenizer, teacher_tokenizer=None, limit=None):
    if not __debug__:
        raise ValueError('Replay requires Python with assertions enabled')
    samples, preparations, scopes = study_inputs(inputs, dataset)
    if limit is not None:
        if dataset != 'wikitq' or not 1 <= limit <= len(samples):
            raise ValueError('An optional limit must select a nonempty WikiTQ prefix')
        samples, preparations = samples[:limit], preparations[:limit]
    report = json.loads((results / 'report.json').read_text(encoding='utf-8'))
    predictions = read_jsonl(results / 'predictions.jsonl')
    plans_path = results / 'teacher-plans.jsonl'
    plans = read_jsonl(plans_path) if dataset == 'wikitq' and plans_path.exists() else None
    if (report['dataset'] != dataset or report['n'] != len(samples) or not report['scores_valid']
            or report['adapter_identity'] != policy['qa_adapter_hashes'][dataset]
            or report['samples_hash'] != digest(samples) or report['preparations_hash'] != digest(preparations)
            or report['declarations_hash'] != digest(scopes) or len(predictions) != len(samples)):
        raise ValueError('Result does not match frozen development inputs')
    if plans is not None and (teacher_tokenizer is None or [p['id'] for p in plans] != [s['id'] for s in samples]):
        raise ValueError('Teacher-plan replay requires aligned plans and the teacher tokenizer')

    pairs, reconstructed = [], 0
    for index, (sample, prep, prediction) in enumerate(zip(samples, preparations, predictions, strict=True)):
        scope = scopes.get(sample['id'])
        options = {'scope': ComparisonScope(tuple(scope['row_ids']), tuple(scope['columns'])),
                   'measure': scope['measure'], 'extreme': scope['extreme']} if scope else {}
        for arm in ARMS:
            saved = prediction[arm]
            if (saved['dataset'], saved['id']) != (dataset, sample['id']):
                raise ValueError('Prediction order or identity changed')
            if dataset == 'wikitq' and plans is None:
                continue
            arm_prep = prep
            if plans is not None:
                original = plans[index][arm]
                teacher = Recorded(original['generation_trace'], teacher_tokenizer)
                arm_prep = (prepare_selected(sample, teacher, cfg(), policy) if arm == 'baseline'
                            else plan_wikitq(sample, teacher, cfg()))
                teacher.finished()
                stable_equal(arm_prep, original, ('status', 'operations', 'failure'))
                trace_equal(arm_prep['generation_trace'], original['generation_trace'])
                metric_equal(arm_prep['metrics'], original['metrics'])
                arm_prep = original
            qa = Recorded(saved['generation_trace'], qa_tokenizer)
            actual = (answer_selected(sample, arm_prep, qa, cfg(), policy) if arm == 'baseline'
                      else answer_candidate(sample, arm_prep, qa, cfg(), **options))
            qa.finished()
            stable_equal(actual, saved, ('status', 'answer', 'failure', 'initial_messages'))
            trace_equal(actual['generation_trace'], saved['generation_trace'])
            metric_equal(actual['metrics'], saved['metrics'])
            reconstructed += 1
        pairs.append(tuple(prediction[arm] for arm in ARMS))

    if dict(Counter(a['status'] + '/' + b['status'] for a, b in pairs)) != report['status_pairs']:
        raise ValueError('Report status counts differ from the paired predictions')
    output.mkdir(parents=True, exist_ok=False)
    scores = summarize(pairs, samples, output, inputs / dataset / 'official')
    if scores != report['scores']:
        raise ValueError('Independently recomputed scores differ')
    audit = {'dataset': dataset, 'n': len(samples), 'report_hash': digest(report),
             'predictions_hash': digest(predictions), 'scores': scores,
             'reconstructed_qa_arms': reconstructed,
             'teacher_plans_available': plans is not None if dataset == 'wikitq' else None}
    (output / 'verification.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return audit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ('inputs', 'results', 'output'):
        parser.add_argument('--' + argument, type=Path, required=True)
    parser.add_argument('--dataset', choices=DATASETS, required=True)
    parser.add_argument('--policy', type=Path, default=Path('configs/retained_method_20261123.json'))
    parser.add_argument('--qa-tokenizer', required=True)
    parser.add_argument('--teacher-tokenizer')
    parser.add_argument('--limit', type=int)
    args = parser.parse_args()
    from transformers import AutoTokenizer
    policy = json.loads(args.policy.read_text(encoding='utf-8'))
    qa = AutoTokenizer.from_pretrained(args.qa_tokenizer, local_files_only=True)
    teacher = (AutoTokenizer.from_pretrained(args.teacher_tokenizer, local_files_only=True)
               if args.teacher_tokenizer else None)
    print(json.dumps(verify(args.inputs, args.results, args.output, args.dataset, policy, qa, teacher, args.limit),
                     ensure_ascii=False))


if __name__ == '__main__':
    main()
