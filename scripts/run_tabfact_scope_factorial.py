"""Measure row and column recovery on the eight frozen TabFact development cases."""

import argparse
from collections import Counter
import os
from pathlib import Path

from diagnose_tabfact_fixed_evidence import GPU0, device_available, read, require, write
from run_tabfact_evidence_crossover import load_inputs
from scripts.run_accuracy_study import cfg
from scripts.verify_representation_study import Recorded, stable_equal, trace_equal
from tableqa.accuracy import direct_preparation, repair_feedback
from tableqa.accuracy_repair import qa_messages
from tableqa.data import digest
from tableqa.evaluation import diagnostic_score
from tableqa.evidence_scope import ComparisonScope, check_scope, evidence_arms, guarded_messages
from tableqa.models import make_model
from tableqa.representation import answer_arm
from tableqa.row_abstracts import CallLedger


REQUIRED_COLUMNS = {
    4: ('c1', 'c3'), 39: ('c0', 'c1'), 41: ('c0', 'c5'), 42: ('c0', 'c5'),
    57: ('c1', 'c3'), 80: ('c2', 'c3'), 89: ('c0', 'c2'), 96: ('c0', 'c4'),
}


def inputs(root):
    config, _, rows = load_inputs(root)
    cases = []
    for index, cols in REQUIRED_COLUMNS.items():
        sample, prep, prediction, _ = rows[index]
        scope = ComparisonScope(tuple(f'r{i}' for i in range(len(sample['table']['rows']))), cols)
        full, arms = evidence_arms(sample, prep, scope)
        audits = {key: check_scope(full, value, scope) for key, value in arms.items()}
        guarded, trigger = guarded_messages(sample, prep, scope)
        messages = {key: qa_messages(sample, evidence, 'template') for key, evidence in arms.items()}
        require(trigger['status'] == 'insufficient_scope' and
                audits['both']['status'] == audits['full']['status'] == 'scope_covered' and
                messages['both'] == guarded, 'Scope regression failed')
        cases.append((index, sample, prep, prediction, messages, audits))
    return config, cases


def evaluate(root, output, run_model):
    from transformers import AutoTokenizer

    config, cases = inputs(root)
    tokenizer = AutoTokenizer.from_pretrained(config['model'], local_files_only=True)
    lengths = [{arm: len(tokenizer.apply_chat_template(prompt, tokenize=True, add_generation_prompt=True))
                for arm, prompt in prompts.items()} for _, _, _, _, prompts, _ in cases]
    require(all(n <= config['max_input_tokens'] for row in lengths for n in row.values()),
            'Frozen arms exceed context')
    manifest = {'model': config, 'case_ids': [case[1]['id'] for case in cases],
                'prompt_lengths': lengths,
                'prompt_hashes': [{arm: digest(prompt) for arm, prompt in case[4].items()} for case in cases],
                'decision': 'both restores all required cells and scores above original and full on the frozen eight'}
    if not run_model:
        print(manifest)
        return
    require(os.environ.get('CUDA_VISIBLE_DEVICES') == GPU0 and device_available(), 'GPU0 must be idle')
    output.mkdir()
    write(output / 'manifest.json', manifest)
    model = make_model(config)
    cumulative = Counter()
    results = []
    for index, sample, prep, original, prompts, audits in cases:
        empty = {'status': 'disabled', 'metrics': CallLedger(None).metrics}
        qa_prep = prep if prep['status'] == 'prepared' else direct_preparation(sample)
        if prep['status'] != 'prepared':
            qa_prep['metrics']['repairs'] = prep['metrics']['repairs']
        archive = read(root / 'seed42-evidence-crossover/results' / f'chain-{index:03}.json')
        full_prediction = archive['prediction']
        require(archive['id'] == sample['id'] and full_prediction['initial_messages'] == prompts['full'],
                'Full-table control changed')
        reusable = {digest(prompts['original']): original}
        # Reuse past calls only if their QA repair allowance matches.
        if qa_prep['metrics']['repairs'] == 0:
            reusable[digest(prompts['full'])] = full_prediction
        arm_scores, predictions = {}, {}
        for arm, prompt in prompts.items():
            key = digest(prompt)

            def predict(backend):
                return answer_arm(sample, qa_prep, empty, 'template', backend, cfg(),
                                  message_builder=lambda *_: prompt, feedback_builder=repair_feedback)

            if key in reusable:
                prediction = reusable[key]
            else:
                prediction = predict(model)
                saved = Recorded(prediction['generation_trace'], tokenizer, prediction['failure'])
                rebuilt = predict(saved)
                saved.finished()
                stable_equal(rebuilt, prediction, ['status', 'answer', 'failure', 'initial_messages'])
                trace_equal(rebuilt['generation_trace'], prediction['generation_trace'])
                cumulative['new_calls'] += len(prediction['generation_trace'])
                reusable[key] = prediction
            predictions[arm] = prediction
            arm_scores[arm] = int(diagnostic_score(prediction, sample))
        result = {'index': index, 'id': sample['id'], 'scores': arm_scores, 'scope': audits}
        write(output / f'{index:03}.json', {**result, 'predictions': predictions})
        results.append(result)
    totals = {arm: sum(row['scores'][arm] for row in results) for arm in cases[0][4]}
    write(output / 'report.json', {'totals': totals, 'n': len(cases), 'new_calls': cumulative['new_calls'],
          'positive_signal': totals['both'] > max(totals['original'], totals['full']), 'cases': results})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('check', 'run'))
    parser.add_argument('root', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    evaluate(args.root, args.output, args.action == 'run')
