"""Confirm two frozen TabFact pipelines on a fresh sample of official validation tables."""

import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import subprocess
from zipfile import ZipFile

from diagnose_tabfact_fixed_evidence import GPU0, device_available, read, require, write
from run_tabfact_evidence_crossover import load_inputs
from scripts.audit_tabfact_repair_isolation import PREFIX, raw_table
from scripts.prepare_role_train_sources import identity, normalized_rows
from scripts.run_accuracy_study import cfg
from scripts.run_domain_supervision import checked
from scripts.verify_representation_study import Recorded, stable_equal, trace_equal
from tableqa.accuracy import direct_preparation
from tableqa.accuracy_repair import answer as direct_answer
from tableqa.clustered import paired_accuracy
from tableqa.data import digest, example, read_jsonl, write_jsonl
from tableqa.domain_pipeline import answer as chain_answer, prepare
from tableqa.domain_training import checkpoint_identity
from tableqa.evaluation import diagnostic_score
from tableqa.models import make_model


SEED = 'tabfact-confirmation-20261210-v1'
ARCHIVE_SHA = '4f0bffb6e53b59760173dac82979a0e5272c2d97514659ac3f4b44c7a008df4a'


def freeze(workspace, output):
    archive = workspace / 'runs/clause-collection-server-ready-20261203/tabfact-official-948b556.zip'
    require(hashlib.sha256(archive.read_bytes()).hexdigest() == ARCHIVE_SHA, 'Official archive changed')
    patterns = ('samples.jsonl', 'samples.json', 'source-samples.jsonl', 'sources.jsonl',
                'chapter3-dev60.jsonl', 'B0.jsonl')
    command = ['rg', '--files', '--no-ignore', 'runs']
    for pattern in patterns:
        command.extend(('-g', pattern))
    names = subprocess.check_output(command, cwd=workspace, text=True, encoding='utf-8').splitlines()
    banned = {k: set() for k in ('table_id', 'structure', 'cell_bag')}
    registry = {}
    for name in sorted(names):
        path = workspace / name
        rows = read_jsonl(path) if path.suffix == '.jsonl' else read(path)
        relevant = [r for r in normalized_rows(rows) if r['dataset'] == 'tabfact']
        if relevant:
            registry[Path(name).as_posix()] = len(relevant)
        for row in relevant:
            tid = row.get('table_id') or row['id'].rsplit(':', 1)[0]
            info = identity(tid, row['table']) if 'table' in row else {'table_id': tid}
            for key, value in info.items():
                banned[key].add(value)
    with ZipFile(archive) as bundle:
        examples = json.loads(bundle.read(PREFIX + 'tokenized_data/val_examples.json'))
        tables = json.loads(bundle.read(PREFIX + 'data/val_id.json'))
        require(len(tables) == len(set(tables)) == len(examples) == 1696 and
                set(tables) == set(examples), 'Official validation table coverage differs')
        selected = []
        for tid in sorted(tables, key=lambda tid: (digest([SEED, tid]), tid)):
            table = raw_table(bundle, tid)
            info = identity(tid, table)
            if any(value in banned[k] for k, value in info.items()):
                continue
            statements, labels, title = examples[tid]
            index = min(range(len(statements)), key=lambda i: (digest([SEED, tid, i]), i))
            selected.append(example('tabfact', 'validation', f'{tid}:{index}', tid, table['headers'],
                                    table['rows'], statements[index], labels[index], title=title))
            for key, value in info.items():
                banned[key].add(value)
            if len(selected) == 100:
                break
    require(len(selected) == 100 and len(registry) > 1, 'Fresh sample or historical registry incomplete')
    output.mkdir()
    write_jsonl(output / 'samples.jsonl', selected)
    write(output / 'selection.json', {'seed': SEED, 'n': 100, 'official_split': 'validation',
          'archive_sha256': ARCHIVE_SHA, 'samples_hash': digest(selected), 'historical_files': registry,
          'selection': 'Fixed hash order, one question per table, exclude prior IDs and table fingerprints',
          'decision': 'Continue controlled supervision ablation only if chain minus direct CI lower bound > 0'})


def protocol(root, output):
    selection = read(output / 'selection.json')
    samples = read_jsonl(output / 'samples.jsonl')
    base_config, checkpoints, development = load_inputs(root)
    _, training_config, sources, _ = checked(root / 'payload/training-data', 'B0')
    require(len(sources) == 71, 'Shared training sample changed')
    excluded = [record['sample'] for record in sources] + [row[0] for row in development]
    reserved = {key: {identity(s['table_id'], s['table'])[key] for s in excluded}
                for key in ('table_id', 'structure', 'cell_bag')}
    require(len(samples) == 100 and digest(samples) == selection['samples_hash'] and
            all(s['split'] == 'validation' and s['dataset'] == 'tabfact' and
                not any(value in reserved[key] for key, value in identity(s['table_id'], s['table']).items())
                for s in samples), 'Confirmation isolation or identity changed')
    value = {'samples_hash': digest(samples), 'settings': vars(cfg()),
             'wire_format': training_config.get('domain_wire_format', 'full-v1'),
             'runner_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
             'models': {arm: {**base_config, 'adapter': str(path)} for arm, path in checkpoints.items()},
             'weights': {arm: checkpoint_identity(path) for arm, path in checkpoints.items()},
             'decision': selection['decision']}
    return value, samples


def evaluate(root, output, arm):
    require(os.environ.get('CUDA_VISIBLE_DEVICES') == GPU0 and device_available(), 'GPU0 must be idle')
    frozen, samples = protocol(root, output)
    require(read(output / 'protocol.json') == frozen, 'Locked protocol changed')
    directory = output / arm
    directory.mkdir()
    model = make_model(frozen['models'][arm])
    settings = cfg()
    wire = frozen['wire_format']
    for i, sample in enumerate(samples):
        if arm == 'chain':
            prep = prepare(sample, model, settings, 'B0', wire_format=wire)
            recorded = Recorded(prep['generation_trace'], model.tokenizer, prep['failure'])
            rebuilt = prepare(sample, recorded, settings, 'B0', wire_format=wire)
            recorded.finished()
            stable_equal(rebuilt, prep, ['operations', 'status', 'evidence', 'trace', 'failure'])
            trace_equal(rebuilt['generation_trace'], prep['generation_trace'])
            answer = lambda model: chain_answer(sample, prep, model, settings, 'B0', wire_format=wire)
        else:
            prep = direct_preparation(sample)
            answer = lambda model: direct_answer(sample, prep, model, settings, 'R2')
        prediction = answer(model)
        recorded = Recorded(prediction['generation_trace'], model.tokenizer, prediction['failure'])
        rebuilt = answer(recorded)
        recorded.finished()
        stable_equal(rebuilt, prediction, ['status', 'answer', 'failure', 'initial_messages'])
        trace_equal(rebuilt['generation_trace'], prediction['generation_trace'])
        write(directory / f'{i:03}.json', {'id': sample['id'], 'preparation_status': prep['status'],
              'preparation': prep, 'prediction': prediction, 'score': diagnostic_score(prediction, sample)})


def verify(root, output):
    frozen, samples = protocol(root, output)
    require(read(output / 'protocol.json') == frozen, 'Locked protocol changed')
    scores, failures, rows = {}, {}, [{} for _ in samples]
    for arm in ('answer_only', 'chain'):
        scores[arm] = []
        failures[arm] = Counter()
        for i, sample in enumerate(samples):
            case = read(output / arm / f'{i:03}.json')
            score = diagnostic_score(case['prediction'], sample)
            require(case['id'] == sample['id'] and score == case['score'], 'Result differs on replay')
            scores[arm].append(score)
            failures[arm]['preparation'] += case['preparation_status'] != 'prepared'
            failures[arm]['end_to_end'] += case['prediction']['status'] != 'ok'
            rows[i].update(id=sample['id'], table_id=sample['table_id'])
            rows[i][arm] = int(score)
    stats = paired_accuracy(samples, scores['answer_only'], scores['chain'])
    write(output / 'report.json', {
        'protocol_hash': digest(frozen), 'paired': stats, 'failures': failures,
        'chain_only_correct': sum(r['chain'] > r['answer_only'] for r in rows),
        'direct_only_correct': sum(r['chain'] < r['answer_only'] for r in rows),
        'continue_ablation': stats['ci95'][0] > 0, 'rows': rows,
    })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('freeze', 'lock', 'chain', 'answer_only', 'verify'))
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    if args.action == 'freeze':
        freeze(args.source, args.output)
    elif args.action == 'lock':
        frozen, _ = protocol(args.source, args.output)
        write(args.output / 'protocol.json', frozen)
    elif args.action == 'verify':
        verify(args.source, args.output)
    else:
        evaluate(args.source, args.output, args.action)


if __name__ == '__main__':
    main()
