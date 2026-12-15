"""Run the frozen 71-source TabFact answer-only control on one card."""

import argparse
import json
import math
import os
from pathlib import Path
import random
import subprocess
import sys

from diagnose_tabfact_fixed_evidence import GPU0, SAMPLE_HASH, device_available, read, require, write
from scripts.run_accuracy_study import cfg
from scripts.run_domain_supervision import checked
from scripts.verify_representation_study import Recorded, metric_equal, stable_equal, trace_equal
from tableqa.accuracy import direct_preparation
from tableqa.accuracy_repair import answer, official_qa_record
from tableqa.data import digest, read_jsonl
from tableqa.domain_training import checkpoint_identity
from tableqa.evaluation import diagnostic_score
from tableqa.models import make_model
from tableqa.training import prepare_training_data, train


def load_control(root):
    from transformers import AutoTokenizer

    control = root / 'seed42-answer-only-71'
    preflight = read(control / 'preflight.json')
    config = preflight['training_config']
    protocol, baseline, source_records, _ = checked(root / 'payload/training-data', 'B0')
    require(protocol['training_ready'] is True and preflight['source_data_protocol_hash'] == digest(protocol),
            'Unapproved or changed training sources')
    records = read_jsonl(control / 'records.jsonl')
    expected = [official_qa_record(r['sample'], None) for r in source_records]
    require(len(expected) == len({r['id'] for r in expected}) == 71, 'Expected 71 distinct shared sources')
    random.Random(42).shuffle(expected)
    expected += expected[:(-len(expected)) % 16]
    require(records == expected and digest(records) == preflight['training_records_hash'],
            'The answer-only schedule changed')
    keys = ('model', 'seed', 'lora_rank', 'lora_alpha', 'learning_rate', 'micro_batch',
            'gradient_accumulation_steps', 'max_epochs')
    require(all(config[key] == baseline[key] for key in keys) and not config.get('initial_adapter'),
            'Training hyperparameters differ from B0')
    tokenizer = AutoTokenizer.from_pretrained(config['model'], local_files_only=True)
    _, stats = prepare_training_data(config, records, tokenizer)
    require(stats == preflight['training_stats'], 'Training budget or exposure changed')
    samples = read_jsonl(root / 'seed42-original-development/samples.jsonl')
    require(len(samples) == 100 and digest(samples) == preflight['development_hash'] == SAMPLE_HASH and
            all(s['dataset'] == 'tabfact' and s['split'] == 'validation' for s in samples),
            'Unexpected evaluation sample')
    require([r['id'] for r in preflight['development_budget']] == [s['id'] for s in samples] and
            all(r['passes'] and r['input_tokens'] <= 3584 for r in preflight['development_budget']),
            'Development inputs exceed the registered budget')
    return control, config, records, samples, tokenizer, preflight


def train_control(root):
    control, config, records, _, _, _ = load_control(root)
    out = control / 'model'
    require(not out.exists(), 'Training directory exists; preserve partial work')
    train({**config, 'record_actual_exposure': True}, records, out)
    observed = read(out / 'training_actual_exposure.json')
    require(observed['optimizer_steps'] == 15 and observed['successful_microbatches'] == 240,
            'Training did not complete the matched schedule')
    history = read(out / 'training_history.json')
    require(all(math.isfinite(row[key]) for row in history for key in ('loss', 'train_loss', 'grad_norm')
                if key in row), 'Nonfinite training history')
    write(control / 'training-verified.json', {
        'steps': observed['optimizer_steps'], 'microbatches': observed['successful_microbatches'],
        'checkpoints': {str(s): checkpoint_identity(out / f'checkpoint-{s}') for s in (5, 10, 15)},
    })


def evaluate(root, step):
    control, config, _, samples, tokenizer, preflight = load_control(root)
    adapter = control / 'model' / f'checkpoint-{step}'
    trained = read(control / 'training-verified.json')
    require(checkpoint_identity(adapter) == trained['checkpoints'][str(step)], 'Adapter changed')
    output = control / f'evaluation-{step}'
    output.mkdir()
    model = make_model({'backend': 'local', 'model': config['model'], 'adapter': str(adapter),
                        'device_map': {'': 0}, 'max_input_tokens': 3584, 'max_new_tokens': 512, 'seed': 42})
    scores = []
    for i, sample in enumerate(samples):
        prep = direct_preparation(sample)
        prediction = answer(sample, prep, model, cfg(), 'R2')
        recorded = Recorded(prediction['generation_trace'], tokenizer, prediction['failure'])
        rebuilt = answer(sample, prep, recorded, cfg(), 'R2')
        recorded.finished()
        stable_equal(rebuilt, prediction, ['status', 'answer', 'failure', 'initial_messages'])
        trace_equal(rebuilt['generation_trace'], prediction['generation_trace'])
        metric_equal(rebuilt['metrics'], prediction['metrics'])
        prompt = prediction['initial_messages']
        input_tokens = len(tokenizer.apply_chat_template(prompt, tokenize=True, add_generation_prompt=True))
        require(input_tokens == preflight['development_budget'][i]['input_tokens'], 'Evaluation prompt changed')
        score = diagnostic_score(prediction, sample)
        require(score == diagnostic_score(rebuilt, sample), 'Replay score changed')
        write(output / f'case-{i:03}.json', {'id': sample['id'], 'prediction': prediction, 'score': score})
        scores.append(score)
    write(output / 'report.json', {'step': step, 'scores': scores, 'accuracy': sum(scores) / len(scores),
                                  'checkpoint_files': checkpoint_identity(adapter), 'replayed': len(scores)})


def batch(root):
    require(os.environ.get('CUDA_VISIBLE_DEVICES') == GPU0, 'Expected only GPU0')
    control = root / 'seed42-answer-only-71'
    completed = []
    try:
        for action in ('train', 'evaluate-5', 'evaluate-10', 'evaluate-15'):
            require(device_available(), f'Assigned GPU0 occupied before {action}')
            subprocess.run([sys.executable, '-B', '-u', __file__, action, str(root)], check=True)
            completed.append(action)
        reports = [read(control / f'evaluation-{s}/report.json') for s in (5, 10, 15)]
        selected = max(reports, key=lambda x: (x['accuracy'], -x['step']))
        orig = root / 'seed42-original-development/evaluations/B0/checkpoint-15'
        baseline = read(orig / 'report.json')
        require(digest(baseline) == read(orig / 'independent-replay.json')['report_hash'], 'B0 report changed')
        differences = [a - b for a, b in zip(selected['scores'], baseline['scores'], strict=True)]
        write(control / 'report.json', {'accuracy': selected['accuracy'], 'step': selected['step'],
              'scores_by_step': {r['step']: r['accuracy'] for r in reports}, 'b0_accuracy': baseline['accuracy'],
              'gains': differences.count(1), 'losses': differences.count(-1), 'net': sum(differences),
              'sample_hash': SAMPLE_HASH})
    finally:
        write(control / 'terminal.json', {'completed': completed, 'passed': (control / 'report.json').exists()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('check', 'batch', 'train', 'evaluate-5', 'evaluate-10', 'evaluate-15'))
    parser.add_argument('root', type=Path)
    args = parser.parse_args()
    if args.action == 'check':
        load_control(args.root)
        print('Matched answer-only preflight passed.')
    elif args.action == 'batch':
        batch(args.root)
    elif args.action == 'train':
        train_control(args.root)
    else:
        evaluate(args.root, int(args.action.split('-')[1]))


if __name__ == '__main__':
    main()
