"""Opt-in evidence candidates from the literature review."""

from functools import partial
import json
import re

from .accuracy import direct_preparation, repair_feedback, semantic_warnings
from .accuracy_repair import qa_messages, transform_plan
from .core import ExecutionError, number
from .data import digest
from .evidence_scope import check_scope, guarded_messages
from .hitab_pipeline import qa_messages as hierarchical_messages
from .hitab_serialization import header, nodes
from .representation import answer_arm, restored_rows
from .row_abstracts import CallLedger, predict_row_qa


def words(value):
    return set(re.findall(r'\w+', str(value).casefold()))


def column_hints(sample):
    """Rank columns by header overlap and exact whole-token cell phrases."""
    table = sample['table']
    question = ' ' + ' '.join(re.findall(r'\w+', sample['question'].casefold())) + ' '
    question_words = words(sample['question'])
    hints = []
    for index, header in enumerate(table['headers']):
        matched = []
        for row_index, row in enumerate(table['rows']):
            value = row[index]
            phrase = ' '.join(re.findall(r'\w+', str(value).casefold())) if value is not None else ''
            if len(phrase) > 1 and (' ' + phrase + ' ') in question:
                matched.append([f'r{row_index}:c{index}', value])
        header_hits = len(words(header) & question_words)
        if header_hits or matched:
            hints.append((header_hits, min(len(matched), 3),
                          {'column': f'c{index}', 'header': header, 'matches': matched[:3]}))
    return [value for _, _, value in sorted(hints, key=lambda h: (-h[0], -h[1]))[:4]]


def plan_wikitq(sample, model, cfg):
    def transform(visible, messages):
        result = transform_plan(visible, messages, 'R2')
        hints = column_hints(visible)
        if hints:
            payload = json.loads(result[1]['content'])
            payload['column_binding_hints'] = hints
            result[1]['content'] = json.dumps(payload, ensure_ascii=False)
        return result
    result = predict_row_qa(sample, model, cfg, preparation_only=True,
                            prompt_transform=transform, feedback_builder=repair_feedback)
    result['condition_audit'] = semantic_warnings(sample, result)
    return result


def comparison_summary(sample, delivered, scope, measure, extreme):
    """Compute an extremum only over an explicit scope with strictly numeric cells."""
    if extreme not in ('min', 'max') or measure not in scope.columns:
        raise ValueError('Invalid comparison request')
    original = restored_rows(sample, direct_preparation(sample))
    audit = check_scope(original, delivered, scope)
    by_id = {row['row_id']: row for row in original}
    try:
        values = {rid: number(next(f['value'] for f in by_id[rid]['fields']
                                  if f['column'] == measure)) for rid in scope.row_ids}
    except ExecutionError:
        return audit, None
    bound = (min if extreme == 'min' else max)(values.values())
    winners = [rid for rid, value in values.items() if value == bound]
    compare_rows = []
    for rid in winners:
        compare_rows.append({'row_id': rid, 'fields': [f for f in by_id[rid]['fields']
                                                       if f['column'] in scope.columns]})
    return audit, {'comparison': extreme, 'measure_column': measure, 'population_rows': list(scope.row_ids),
                   'ties': compare_rows}


def fetaqa_messages(sample, rows, arm='table'):
    messages = qa_messages(sample, rows, arm)
    payload = json.loads(messages[1]['content'])
    baseline = payload['evidence']
    payload['evidence'] = {'format': 'source_records', 'columns': baseline['columns'], 'rows': [
        {'row_id': row['row_id'],
         'attributes': {f['column']: f['value'] for f in row['fields']},
         'source_cells': row['source_cells']} for row in rows]}
    messages[1]['content'] = json.dumps(payload, ensure_ascii=False, separators=(',', ':'))
    return messages


def hitab_messages(sample, rows, arm='table'):
    """Link retained source cells directly to both canonical header axes."""
    messages = hierarchical_messages(sample, rows, arm)
    payload = json.loads(messages[1]['content'])
    width = sample['_hitab']['raw_width']
    raw = sample['table']['rows']
    paths = {}
    row_ids = set()
    for row in rows:
        for cell in row['source_cells']:
            match = re.fullmatch(r'r(\d+):(c\d+)', cell)
            if not match:
                continue
            row_index, column = int(match[1]), match[2]
            col_index = int(column[1:])
            if row_index >= len(raw) or col_index >= width:
                continue
            row_id = f'r{row_index}'
            row_ids.add(row_id)
            if column not in paths:
                encoded = header(sample['table']['headers'][col_index])
                if isinstance(encoded, list):
                    paths[column] = encoded[1]
    payload['retained_source_header_paths'] = {
        'row_paths': {rid: [nodes(path) for path in json.loads(raw[int(rid[1:])][width])]
                      for rid in sorted(row_ids, key=lambda value: int(value[1:]))},
        'column_paths': paths,
    }
    messages[1]['content'] = json.dumps(payload, ensure_ascii=False, separators=(',', ':'))
    return messages


def _tabfact_messages(scope, measure, extreme, preparation, sample, rows, arm):
    messages = qa_messages(sample, rows, arm)
    audit, summary = comparison_summary(sample, rows, scope, measure, extreme)
    if summary is None:
        return guarded_messages(sample, preparation, scope)[0] if audit['status'] == 'insufficient_scope' else messages
    payload = json.loads(messages[1]['content'])
    payload['executed_comparison'] = summary
    messages[1]['content'] = json.dumps(payload, ensure_ascii=False)
    return messages


def answer_candidate(sample, preparation, model, cfg, *, scope=None, measure=None, extreme=None):
    dataset = sample['dataset']
    if dataset == 'tabfact' and scope is not None:
        builder = partial(_tabfact_messages, scope, measure, extreme, preparation)
        arm = 'template'
    elif dataset == 'fetaqa':
        builder, arm = fetaqa_messages, 'table'
    elif dataset == 'hitab':
        builder, arm = lambda _sample, rows, arm: hitab_messages(sample, rows, arm), 'table'
    elif dataset in ('tabfact', 'wikitq'):
        builder, arm = qa_messages, 'template'
    else:
        raise ValueError('Unknown literature candidate dataset')
    original = preparation
    if dataset == 'tabfact' and scope is not None and preparation['status'] != 'prepared':
        preparation = direct_preparation(sample)
        preparation['metrics'] = original['metrics']
    empty = {'status': 'disabled', 'metrics': {**CallLedger(None).metrics, 'total_seconds': 0.}}
    result = answer_arm(sample, preparation, empty, arm, model, cfg,
                        message_builder=builder, feedback_builder=repair_feedback)
    result.update(candidate='literature-evidence-v1', upstream_preparation_hash=digest(original))
    return result
