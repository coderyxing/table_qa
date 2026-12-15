"""Check explicitly specified comparison cells at the QA evidence boundary."""

from dataclasses import dataclass
import json

from .accuracy import direct_preparation
from .accuracy_repair import qa_messages
from .core import TableState, run_plan
from .inference import public
from .representation import restored_rows
from .row_abstracts import source_rows


@dataclass(frozen=True)
class ComparisonScope:
    row_ids: tuple[str, ...]
    columns: tuple[str, ...]


def check_scope(original, delivered, scope):
    """Require the original value for every requested row and column."""
    source = {row['row_id']: {f['column']: f['value'] for f in row['fields']} for row in original}
    evidence = {row['row_id']: {f['column']: f['value'] for f in row['fields']} for row in delivered}
    if (not scope.row_ids or not scope.columns or
            any(column not in source.get(rid, {}) for rid in scope.row_ids for column in scope.columns)):
        raise ValueError('Scope must name actual original rows and columns')
    missing = []
    for rid in scope.row_ids:
        actual = evidence.get(rid, {})
        for col in scope.columns:
            expected = source[rid][col]
            if col not in actual or type(actual[col]) is not type(expected) or actual[col] != expected:
                missing.append({'row_id': rid, 'column': col})
    return {'status': 'insufficient_scope' if missing else 'scope_covered',
            'required_rows': list(scope.row_ids), 'required_columns': list(scope.columns),
            'missing_cells': missing}


def evidence_arms(sample, preparation, scope):
    """Expand each axis separately using original cells and stable coordinates."""
    full = restored_rows(sample, direct_preparation(sample))
    original, columns = [], ()
    if preparation['status'] == 'prepared':
        state, _ = run_plan(TableState.from_table(sample['table']), preparation['operations'])
        original = source_rows(public(sample), state, preparation['operations'])
        columns = tuple(state.columns)
    original_ids = tuple(r['row_id'] for r in original)
    raw_cells = {r['row_id']: {f['column']: f['value'] for f in r['fields']} for r in full}
    if any(f['column'] not in raw_cells.get(row['row_id'], {}) or
           f['value'] != raw_cells[row['row_id']][f['column']] for row in original for f in row['fields']):
        raise ValueError('Axis expansion requires original, unaggregated evidence cells')
    original_rows = {row['row_id']: row for row in full}
    row_union = tuple(dict.fromkeys((*original_ids, *scope.row_ids)))
    col_union = set(columns) | set(scope.columns)

    def project(ids, cols):
        return [{**original_rows[rid], 'fields': [f for f in original_rows[rid]['fields']
                                                 if f['column'] in cols]}
                for rid in ids] if cols else []

    return full, {'original': original, 'rows': project(row_union, columns),
                  'columns': project(original_ids, col_union), 'both': project(row_union, col_union),
                  'full': full}


def guarded_messages(sample, preparation, scope, *, include_metadata=False):
    """Check at delivery and recover the missing comparison cells when possible."""
    original = restored_rows(sample, direct_preparation(sample))
    delivered = restored_rows(sample, preparation) if preparation['status'] == 'prepared' else []
    audit = check_scope(original, delivered, scope)
    if audit['status'] == 'insufficient_scope':
        try:
            _, arms = evidence_arms(sample, preparation, scope)
            delivered = arms['both']
            audit['fallback'] = 'restore_comparison_rows_and_columns'
        except ValueError:
            delivered = original
            audit['fallback'] = 'original_table_after_derived_evidence'
        if check_scope(original, delivered, scope)['status'] != 'scope_covered':
            raise ValueError('Fallback does not cover the declared scope')
    messages = qa_messages(sample, delivered, 'template')
    if include_metadata:
        payload = json.loads(messages[1]['content'])
        payload['comparison_scope'] = {'row_ids': audit['required_rows'],
                                       'columns': audit['required_columns']}
        messages[1]['content'] = json.dumps(payload, ensure_ascii=False)
    return messages, audit
