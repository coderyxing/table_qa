"""Replay frozen full-table answers for development cases with a lost comparison scope."""

import argparse
from pathlib import Path

from diagnose_tabfact_fixed_evidence import read, require, write
from run_tabfact_evidence_crossover import load_inputs
from scripts.run_accuracy_study import cfg
from scripts.verify_representation_study import Recorded, stable_equal, trace_equal
from tableqa.accuracy import direct_preparation
from tableqa.accuracy_repair import answer, qa_messages
from tableqa.clustered import paired_accuracy
from tableqa.core import TableState, number, run_plan
from tableqa.data import digest
from tableqa.evaluation import diagnostic_score
from tableqa.representation import restored_rows


# Reviewed from the frozen question and table headers. The requested population
# in these cases is the table itself. Cases with a conditional scope stay out.
FULL_SCOPE = {
    4: 'minimum speed across racers',
    23: 'minimum attendance across the supplied 1963 season games',
    39: 'latest establishment across the listed halls',
    41: 'minimum attendance across the supplied games',
    42: 'maximum attendance across the supplied games',
    57: 'latest first election across the supplied candidates',
    63: 'highest draft pick across the supplied history',
    80: 'maximum ERP across the supplied stations',
    89: 'minimum 2011 tourism receipts across 13 listed countries',
    96: 'minimum medal total across the supplied nations',
}


def counterfactual():
    """Changing only a rival can reverse a claim while filtered evidence stays identical."""
    selected, extended, truths = [], [], []
    for rival in ('110', '90'):
        sample = {'table': {'headers': ['racer', 'speed'], 'rows': [['A', '100'], ['B', rival]]},
                  'id': 'synthetic', 'dataset': 'tabfact', 'task': 'verification',
                  'question': 'A recorded the lowest speed.'}
        state = TableState.from_table(sample['table'])
        filtered, _ = run_plan(state, [
            {'op': 'filter', 'column': 'c0', 'cmp': 'eq', 'value': 'A', 'type': 'text'},
        ])
        selected.append(filtered.rows)
        extended.append(restored_rows(sample, direct_preparation(sample)))
        truths.append(number(state.rows[0]['c1']) < number(state.rows[1]['c1']))
    require(selected[0] == selected[1] and extended[0] != extended[1] and truths == [True, False],
            'Counterfactual does not distinguish the rival')
    return {'filtered_evidence_equal': True, 'restored_evidence_differs': True, 'expected_truths': truths}


def audit(root, output):
    from transformers import AutoTokenizer

    fixture = counterfactual()
    config, _, rows = load_inputs(root)
    tokenizer = AutoTokenizer.from_pretrained(config['model'], local_files_only=True)
    crossover = root / 'seed42-evidence-crossover'
    terminal = read(crossover / 'terminal.json')
    require(terminal == {'exit_code': 0, 'completed': ['full', 'executed']}, 'Crossover incomplete')
    baseline, scores, selected = [], [], []
    for index, (sample, prep, original, _) in enumerate(rows):
        score = diagnostic_score(original, sample)
        baseline.append(score)
        missing = prep['status'] != 'prepared'
        retained = set() if missing else {r['row_id'] for r in restored_rows(sample, prep)}
        all_rows = {f'r{i}' for i in range(len(sample['table']['rows']))}
        # A completed extreme or aggregation can preserve a valid summary of
        # the comparison population even when few rows reach the answer.
        summarized = any(op['op'] in ('select', 'group_aggregate') for op in prep['operations'])
        if index not in FULL_SCOPE or summarized or retained == all_rows:
            scores.append(score)
            continue
        direct = direct_preparation(sample)
        full_case = read(crossover / 'results' / f'chain-{index:03}.json')
        prediction = full_case['prediction']
        messages = qa_messages(sample, restored_rows(sample, direct), 'template')
        require(full_case['id'] == sample['id'] and prediction['initial_messages'] == messages and
                full_case['prompt_hash'] == digest(messages), 'Archived full-table prompt differs')
        recorded = Recorded(prediction['generation_trace'], tokenizer, prediction['failure'])
        replayed = answer(sample, direct, recorded, cfg(), 'R2')
        recorded.finished()
        stable_equal(replayed, prediction, ['status', 'answer', 'failure', 'initial_messages'])
        trace_equal(replayed['generation_trace'], prediction['generation_trace'])
        new_score = diagnostic_score(replayed, sample)
        require(new_score == full_case['score'], 'Archived score differs')
        scores.append(new_score)
        selected.append({'index': index, 'id': sample['id'], 'scope': FULL_SCOPE[index],
                         'original_rows': len(retained), 'full_rows': len(all_rows),
                         'original_preparation_failed': missing, 'baseline': score, 'restored': new_score})
    require(len(scores) == 100 and sum(baseline) == 69, 'Baseline coverage changed')
    write(output, {
        'method': 'manual full-table scope classification, then restore omitted comparison rows',
        'counterfactual': fixture, 'scope_candidates': FULL_SCOPE, 'selected': selected,
        'paired': paired_accuracy([r[0] for r in rows], baseline, scores),
        'gained': sum(row['restored'] > row['baseline'] for row in selected),
        'lost': sum(row['restored'] < row['baseline'] for row in selected),
        'new_generation_calls': 0,
    })


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    audit(args.root, args.output)
