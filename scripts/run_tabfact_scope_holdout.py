"""Prospectively test the comparison-evidence fallback on fresh validation tables."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from zipfile import ZipFile

from diagnose_tabfact_fixed_evidence import GPU0, device_available, read, require, write
from run_tabfact_evidence_crossover import load_inputs
from run_tabfact_frozen_confirmation import ARCHIVE_SHA
from scripts.audit_tabfact_repair_isolation import PREFIX, raw_table
from scripts.prepare_role_train_sources import identity, normalized_rows
from scripts.run_accuracy_study import cfg
from scripts.verify_representation_study import Recorded, stable_equal, trace_equal
from tableqa.accuracy import direct_preparation, repair_feedback
from tableqa.accuracy_repair import answer
from tableqa.clustered import paired_accuracy
from tableqa.data import digest, example, read_jsonl, write_jsonl
from tableqa.domain_pipeline import prepare
from tableqa.evaluation import diagnostic_score
from tableqa.evidence_scope import ComparisonScope, guarded_messages
from tableqa.models import make_model
from tableqa.representation import answer_arm
from tableqa.row_abstracts import CallLedger


SEED = 'tabfact-fresh-comparison-safety-net-20261210'
COUNT = 7
GLOBAL = re.compile(r'\b(?:than any other|of all|among all|across all|(?:in|on) the (?:table|list))\b')
EXTREME = re.compile(r'\b(?:highest|lowest|largest|smallest|least|most|fewest|fastest|slowest|maximum|minimum)\b')
BOUNDED = re.compile(r'\b(?:before|after|during|between|where|when|except)\b')
METRICS = re.compile(r'\b(?:attendance|speed|points?|score|population|capacity|height|distance|total|time|weight|wins?|votes?|length|area|medals?|rank)\b')


def declared_columns(question, headers):
    """Leave conditional or ambiguous populations outside this conservative rule."""
    question = question.casefold()
    if not GLOBAL.search(question) or not EXTREME.search(question) or BOUNDED.search(question):
        return ()
    # The selection rule requires a metric mention. Scope itself also includes
    # the row identifier, which is not necessarily the first column.
    words = set(METRICS.findall(question))
    match = [i for i, header in enumerate(headers) if words & set(METRICS.findall(header.casefold()))]
    return ('c0', f'c{match[0]}') if len(match) == 1 and match[0] else ()


def lock_policy(output):
    original = read(output / 'protocol.json')
    samples = read_jsonl(output / 'samples.jsonl')
    require(digest(samples) == original['samples_hash'] and len(samples) == COUNT, 'Frozen sample changed')
    scopes = {}
    for sample in samples:
        headers = [h.casefold() for h in sample['table']['headers']]
        metric = original['columns'][sample['id']][1]
        subjects = [f'c{i}' for i, h in enumerate(headers) if h in
                    {'nation', 'county', 'team', 'opponent', 'driver'}]
        # "Only show up 1 time" refers to the frequency of the bike, not
        # a min/max over the race time column.
        scopes[sample['id']] = ([*subjects, metric] if len(subjects) == 1 else [])
    require(sum(bool(cols) for cols in scopes.values()) == 6, 'Reviewed scope coverage changed')
    write(output / 'policy.json', {**original, 'columns': scopes,
          'protocol_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
          'trigger': 'single reviewed subject and measure for a global comparison, with insufficient_scope'})


def freeze(workspace, output):
    archive = workspace / 'runs/clause-collection-server-ready-20261203/tabfact-official-948b556.zip'
    require(hashlib.sha256(archive.read_bytes()).hexdigest() == ARCHIVE_SHA, 'Official archive changed')
    names = subprocess.check_output(
        ['rg', '--files', '--no-ignore', 'runs', '-g', 'samples.jsonl', '-g', 'samples.json',
         '-g', 'sources.jsonl', '-g', 'source-samples.jsonl', '-g', 'B0.jsonl', '-g', 'chapter3-dev60.jsonl'],
        cwd=workspace, text=True, encoding='utf-8').splitlines()
    excluded = {key: set() for key in ('table_id', 'structure', 'cell_bag')}
    for name in names:
        path = workspace / name
        records = read_jsonl(path) if path.suffix == '.jsonl' else read(path)
        for row in normalized_rows(records):
            if row['dataset'] != 'tabfact':
                continue
            tid = row.get('table_id') or row['id'].rsplit(':', 1)[0]
            fingerprint = identity(tid, row['table']) if 'table' in row else {'table_id': tid}
            for key, value in fingerprint.items():
                excluded[key].add(value)
    selected, declarations = [], {}
    with ZipFile(archive) as bundle:
        records = json.loads(bundle.read(PREFIX + 'tokenized_data/val_examples.json'))
        require(len(records) == 1696, 'Official validation table count changed')
        for tid in sorted(records, key=lambda value: (digest([SEED, value]), value)):
            if tid in excluded['table_id']:
                continue
            statements, labels, title = records[tid]
            if not any(GLOBAL.search(q.casefold()) and EXTREME.search(q.casefold()) for q in statements):
                continue
            table = raw_table(bundle, tid)
            fingerprint = identity(tid, table)
            if len(table['rows']) < 2 or any(value in excluded[key] for key, value in fingerprint.items()):
                continue
            for i in sorted(range(len(statements)), key=lambda index: (digest([SEED, tid, index]), index)):
                cols = declared_columns(statements[i], table['headers'])
                if cols:
                    uid = f'{tid}:{i}'
                    selected.append(example('tabfact', 'validation', uid, tid, table['headers'],
                                            table['rows'], statements[i], labels[i], title=title))
                    declarations[uid] = list(cols)
                    for key, value in fingerprint.items():
                        excluded[key].add(value)
                    break
            if len(selected) == COUNT:
                break
    require(len(selected) == COUNT, f'Only {len(selected)} eligible fresh items')
    output.mkdir()
    write_jsonl(output / 'samples.jsonl', selected)
    write(output / 'protocol.json', {'samples_hash': digest(selected), 'columns': declarations, 'seed': SEED,
          'trigger': 'explicit global extreme, one named measure, and the checker reports insufficient_scope',
          'protocol_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
          'continue_if': 'net gain > 0 and paired CI lower bound > 0 and the development precision gate passed'})


def evaluate(root, output):
    require(os.environ.get('CUDA_VISIBLE_DEVICES') == GPU0 and device_available(), 'GPU0 must be idle')
    protocol = read(output / 'policy.json')
    samples = read_jsonl(output / 'samples.jsonl')
    require(digest(samples) == protocol['samples_hash'] and len(samples) == COUNT and
            protocol['protocol_sha256'] == hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'Frozen sample or policy changed')
    config, _, development = load_inputs(root)
    train = read_jsonl(root / 'payload/training-data/B0.jsonl')
    prior = read_jsonl(root / 'seed42-independent-confirmation/samples.jsonl')
    excluded = [row[0] for row in development] + [row['sample'] for row in train] + prior
    for key in ('table_id', 'structure', 'cell_bag'):
        blocked = {identity(s['table_id'], s['table'])[key] for s in excluded}
        current = {identity(s['table_id'], s['table'])[key] for s in samples}
        require(len(current) == COUNT and not current & blocked, 'Scope holdout overlaps an earlier table')
    wire = read(root / 'payload/training-data/config.json').get('domain_wire_format', 'full-v1')
    model = make_model(config)
    settings = cfg()
    scores, records = [], []
    for i, sample in enumerate(samples):
        declared = tuple(protocol['columns'][sample['id']])
        prep = prepare(sample, model, settings, 'B0', wire_format=wire)
        trace = Recorded(prep['generation_trace'], model.tokenizer, prep['failure'])
        restored = prepare(sample, trace, settings, 'B0', wire_format=wire)
        trace.finished()
        stable_equal(restored, prep, ['operations', 'status', 'failure', 'trace'])
        base = answer(sample, prep, model, settings, 'R2')
        recorded = Recorded(base['generation_trace'], model.tokenizer, base['failure'])
        baseline_replay = answer(sample, prep, recorded, settings, 'R2')
        recorded.finished()
        stable_equal(baseline_replay, base, ['answer', 'status', 'failure', 'initial_messages'])
        candidate = base
        audit = {'status': 'not_applicable'}
        if declared:
            scope = ComparisonScope(tuple(f'r{j}' for j in range(len(sample['table']['rows']))), declared)
            messages, audit = guarded_messages(sample, prep, scope)
        if audit['status'] == 'insufficient_scope':
            handoff = prep if prep['status'] == 'prepared' else direct_preparation(sample)
            if prep['status'] != 'prepared':
                handoff['metrics']['repairs'] = prep['metrics']['repairs']
            empty = {'status': 'disabled', 'metrics': CallLedger(None).metrics}

            def predict(backend):
                return answer_arm(sample, handoff, empty, 'template', backend, settings,
                                  message_builder=lambda *_: messages, feedback_builder=repair_feedback)

            candidate = predict(model)
            replay = Recorded(candidate['generation_trace'], model.tokenizer, candidate['failure'])
            rebuilt = predict(replay)
            replay.finished()
            stable_equal(rebuilt, candidate, ['answer', 'status', 'failure', 'initial_messages'])
            trace_equal(rebuilt['generation_trace'], candidate['generation_trace'])
        before, after = (int(diagnostic_score(p, sample)) for p in (base, candidate))
        scores.append((before, after))
        record = {'index': i, 'id': sample['id'], 'before': before, 'after': after, 'scope': audit}
        records.append(record)
        write(output / f'{i:03}.json', {**record, 'baseline': base, 'candidate': candidate, 'preparation': prep})
    before, after = zip(*scores)
    factorial = read(root / 'seed42-scope-factorial/results/report.json')
    paired = paired_accuracy(samples, before, after)
    write(output / 'report.json', {'paired': paired, 'records': records,
          'triggered': sum(r['scope']['status'] == 'insufficient_scope' for r in records),
          'gained': sum(y > x for x, y in scores), 'lost': sum(y < x for x, y in scores),
          'continue': factorial['positive_signal'] and paired['ci95'][0] > 0})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('freeze', 'lock', 'run'))
    parser.add_argument('root', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    if args.action == 'freeze':
        freeze(args.root, args.output)
    elif args.action == 'lock':
        lock_policy(args.output)
    else:
        evaluate(args.root, args.output)
