"""Test targeted planning feedback on the three archived numeric failures."""

import argparse
from functools import partial
import json
import os
from pathlib import Path

from diagnose_tabfact_fixed_evidence import GPU0, device_available, read, require, write
from run_tabfact_evidence_crossover import load_inputs
from scripts.run_accuracy_study import cfg
from scripts.verify_representation_study import Recorded, stable_equal, trace_equal
from tableqa.accuracy import repair_feedback
from tableqa.accuracy_repair import answer
from tableqa.core import ExecutionError
from tableqa.data import digest
from tableqa.domain_supervision import transform
from tableqa.evaluation import diagnostic_score
from tableqa.models import make_model
from tableqa.row_abstracts import predict_row_qa


def numeric_retry_feedback(exc):
    feedback = repair_feedback(exc)
    if isinstance(exc, ExecutionError) and str(exc).startswith('Ambiguous numeric value:'):
        feedback['instruction'] = (
            'Recheck the original column header, actual cell format, and the statement. '
            'For exact matches on displayed strings such as a value with units or a score, '
            'use text equality only when the statement calls for exact equality. '
            'For a numeric comparison use a column with directly comparable numbers. '
            'A missing marker is not zero. Do not extract the first number from a score, '
            'range or compound cell. If the relevant values need interpretation, preserve '
            'their original text, entity and comparison scope for the answer stage. '
            'Keep all conditions and end with Generate_key_rows_abstract.'
        )
    return feedback


def prepare(sample, model, wire, feedback):
    return predict_row_qa(sample, model, cfg(), preparation_only=True,
                          prompt_transform=partial(transform, group='B0', wire_format=wire),
                          feedback_builder=feedback)


class ReplayFirstCall:
    def __init__(self, first, next_model):
        self.first = first
        self.next_model = next_model
        self.calls = 0

    def generate(self, messages):
        self.calls += 1
        if self.calls == 1:
            return self.first.generate(messages)
        require(self.calls == 2, 'Expected at most one new planning call')
        return self.next_model.generate(messages)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('check', 'run'))
    parser.add_argument('root', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    from transformers import AutoTokenizer

    model_config, _, rows = load_inputs(args.root)
    training = read(args.root / 'payload/training-data/config.json')
    wire = training.get('domain_wire_format', 'full-v1')
    tokenizer = AutoTokenizer.from_pretrained(model_config['model'], local_files_only=True)
    answer_scores, cases = [], []
    for i, (sample, prep, prediction, _) in enumerate(rows):
        answer_scores.append(diagnostic_score(prediction, sample))
        first = prep['generation_trace'][0]
        numeric_failure = first.get('error', '').startswith('Ambiguous numeric value:') if first.get('error') else False
        if prep['status'] != 'prepared' and numeric_failure:
            cases.append((i, sample, prep))
    require([i for i, _, _ in cases] == [4, 17, 20] and sum(answer_scores) == 69, 'Frozen cases changed')
    for _, sample, prep in cases:
        recorded = Recorded(prep['generation_trace'], tokenizer, prep['failure'])
        restored = prepare(sample, recorded, wire, repair_feedback)
        recorded.finished()
        stable_equal(restored, prep, ['status', 'operations', 'errors', 'failure', 'trace'])
        trace_equal(restored['generation_trace'], prep['generation_trace'])
    manifest = {'case_ids': [s['id'] for _, s, _ in cases], 'model': model_config,
                'baseline_correct': 69, 'max_new_calls': 6,
                'instruction_hash': digest(numeric_retry_feedback(ExecutionError('Ambiguous numeric value: fixture')))}
    if args.action == 'check':
        print(json.dumps(manifest))
        return

    require(os.environ.get('CUDA_VISIBLE_DEVICES') == GPU0 and device_available(), 'GPU0 must be idle')
    args.output.mkdir()
    write(args.output / 'manifest.json', manifest)
    model = make_model(model_config)
    results = []
    for i, sample, original in cases:
        first = Recorded(original['generation_trace'][:1], tokenizer)
        replay = ReplayFirstCall(first, model)
        candidate = prepare(sample, replay, wire, numeric_retry_feedback)
        first.finished()
        require(replay.calls == 2, 'Missing targeted planning retry')
        recorded = Recorded(candidate['generation_trace'], tokenizer, candidate['failure'])
        rebuilt = prepare(sample, recorded, wire, numeric_retry_feedback)
        recorded.finished()
        stable_equal(rebuilt, candidate, ['status', 'operations', 'errors', 'failure', 'trace'])
        trace_equal(rebuilt['generation_trace'], candidate['generation_trace'])
        prediction = answer(sample, candidate, model, cfg(), 'R2')
        saved_qa = Recorded(prediction['generation_trace'], tokenizer, prediction['failure'])
        rebuilt_qa = answer(sample, candidate, saved_qa, cfg(), 'R2')
        saved_qa.finished()
        stable_equal(rebuilt_qa, prediction, ['status', 'answer', 'failure', 'initial_messages'])
        trace_equal(rebuilt_qa['generation_trace'], prediction['generation_trace'])
        score = diagnostic_score(prediction, sample)
        result = {'index': i, 'id': sample['id'], 'score': score, 'status': candidate['status'],
                  'operations': candidate['operations'], 'failure': candidate['failure'],
                  'new_qa_calls': len(prediction['generation_trace'])}
        results.append(result)
        write(args.output / f'{i:03}.json', {'preparation': candidate, 'prediction': prediction, **result})
    require(len(results) + sum(row['new_qa_calls'] for row in results) <= manifest['max_new_calls'],
            'Planning and QA exceeded the frozen call budget')
    write(args.output / 'report.json', {'results': results, 'baseline_correct': 69,
          'candidate_correct': 69 + sum(row['score'] for row in results), 'n': 100})


if __name__ == '__main__':
    main()
