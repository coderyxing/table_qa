"""Cross the two frozen TabFact checkpoints with full-table and B0 evidence."""

import argparse
import os
from pathlib import Path

from diagnose_tabfact_fixed_evidence import GPU0, SAMPLE_HASH, device_available, read, require, write
from scripts.run_accuracy_study import cfg
from scripts.verify_representation_study import Recorded, stable_equal, trace_equal
from tableqa.accuracy import direct_preparation
from tableqa.accuracy_repair import answer
from tableqa.data import digest, read_jsonl
from tableqa.domain_training import checkpoint_identity
from tableqa.evaluation import diagnostic_score, paired_bootstrap
from tableqa.models import make_model


def load_inputs(root):
    original = root / 'seed42-original-development'
    chain = original / 'evaluations/B0/checkpoint-15'
    direct = root / 'seed42-answer-only-71'
    full = direct / 'evaluation-15'
    samples = read_jsonl(original / 'samples.jsonl')
    require(len(samples) == 100 and digest(samples) == SAMPLE_HASH and
            all(s['split'] == 'validation' and s['dataset'] == 'tabfact' for s in samples),
            'Original TabFact development sample changed')
    chain_report = read(chain / 'report.json')
    chain_protocol = read(chain / 'protocol.json')
    replay = read(chain / 'independent-replay.json')
    require(replay['passed'] and digest(chain_report) == replay['report_hash'] and
            digest(chain_protocol) == replay['protocol_hash'], 'B0 verification changed')
    full_report = read(full / 'report.json')
    require(read(direct / 'terminal.json')['passed'] and full_report['replayed'] == 100,
            'Answer-only verification missing')
    config = chain_protocol['model']
    checkpoints = {
        'chain': Path(config['adapter']),
        'answer_only': direct / 'model/checkpoint-15',
    }
    require(checkpoint_identity(checkpoints['chain']) == chain_protocol['checkpoint_files'] and
            checkpoint_identity(checkpoints['answer_only']) == full_report['checkpoint_files'],
            'Adapter changed')
    rows = []
    for index, sample in enumerate(samples):
        chain_case = read(chain / f'case-{index:03}.json')
        full_case = read(full / f'case-{index:03}.json')
        require(chain_case['binding'] == digest([chain_protocol, sample]) and full_case['id'] == sample['id'],
                'Mismatch in the paired samples')
        chain_pred, full_pred = chain_case['prediction'], full_case['prediction']
        require(diagnostic_score(chain_pred, sample) == chain_report['scores'][index] and
                diagnostic_score(full_pred, sample) == full_report['scores'][index],
                'Archived score changed')
        rows.append((sample, chain_case['preparation'], chain_pred, full_pred))
    return config, checkpoints, rows


def compare(chain_scores, answer_scores):
    return {
        'n': len(chain_scores),
        'chain_correct': sum(chain_scores),
        'answer_only_correct': sum(answer_scores),
        'chain_only_correct': sum(a > b for a, b in zip(chain_scores, answer_scores, strict=True)),
        'answer_only_only_correct': sum(a < b for a, b in zip(chain_scores, answer_scores, strict=True)),
        'descriptive_paired_interval': paired_bootstrap(chain_scores, answer_scores),
    }


def run(root, output):
    require(os.environ.get('CUDA_VISIBLE_DEVICES') == GPU0 and device_available(), 'GPU0 must be idle')
    config, checkpoints, rows = load_inputs(root)
    output.mkdir()
    model = make_model({**config, 'adapter': str(checkpoints['chain'])})
    for index, (sample, _, _, full_pred) in enumerate(rows):
        prep = direct_preparation(sample)
        pred = answer(sample, prep, model, cfg(), 'R2')
        require(pred['initial_messages'] == full_pred['initial_messages'], 'Paired prompt changed')
        recorded = Recorded(pred['generation_trace'], model.tokenizer, pred['failure'])
        rebuilt = answer(sample, prep, recorded, cfg(), 'R2')
        recorded.finished()
        stable_equal(rebuilt, pred, ['status', 'answer', 'failure', 'initial_messages'])
        trace_equal(rebuilt['generation_trace'], pred['generation_trace'])
        write(output / f'chain-{index:03}.json', {
            'id': sample['id'], 'prompt_hash': digest(pred['initial_messages']),
            'prediction': pred, 'score': diagnostic_score(pred, sample),
        })


def finish(root, output):
    config, checkpoints, rows = load_inputs(root)
    model = make_model({**config, 'adapter': str(checkpoints['answer_only'])})
    paired_rows = []
    for index, (sample, prep, chain_pred, full_pred) in enumerate(rows):
        base = read(output / f'chain-{index:03}.json')
        require(base['id'] == sample['id'] and base['prompt_hash'] == digest(full_pred['initial_messages']),
                'Full-table pair changed')
        row = {'id': sample['id'], 'chain_full': base['score'],
               'answer_only_full': diagnostic_score(full_pred, sample), 'chain_executed': None,
               'answer_only_executed': None}
        if prep['status'] == 'prepared':
            pred = answer(sample, prep, model, cfg(), 'R2')
            require(pred['initial_messages'] == chain_pred['initial_messages'], 'Executed-evidence pair changed')
            recorded = Recorded(pred['generation_trace'], model.tokenizer, pred['failure'])
            rebuilt = answer(sample, prep, recorded, cfg(), 'R2')
            recorded.finished()
            stable_equal(rebuilt, pred, ['status', 'answer', 'failure', 'initial_messages'])
            trace_equal(rebuilt['generation_trace'], pred['generation_trace'])
            row['chain_executed'] = diagnostic_score(chain_pred, sample)
            row['answer_only_executed'] = diagnostic_score(pred, sample)
            write(output / f'answer_only-{index:03}.json', {
                'id': sample['id'], 'prediction': pred, 'score': row['answer_only_executed'],
            })
        paired_rows.append(row)
    eligible = [r for r in paired_rows if r['chain_executed'] is not None]
    write(output / 'report.json', {
        'full_table': compare([r['chain_full'] for r in paired_rows], [r['answer_only_full'] for r in paired_rows]),
        'executed_evidence': compare([r['chain_executed'] for r in eligible],
                                     [r['answer_only_executed'] for r in eligible]),
        'executed_evidence_missing': len(rows) - len(eligible), 'rows': paired_rows,
    })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('check', 'full', 'executed'))
    parser.add_argument('root', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    if args.action == 'check':
        _, _, rows = load_inputs(args.root)
        print('Frozen pairs:', len(rows), sum(r[1]['status'] == 'prepared' for r in rows))
    elif args.action == 'full':
        run(args.root, args.output)
    else:
        require(os.environ.get('CUDA_VISIBLE_DEVICES') == GPU0 and device_available(), 'GPU0 must be idle')
        finish(args.root, args.output)


if __name__ == '__main__':
    main()
