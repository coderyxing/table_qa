"""Read the unfiltered source only after a failed operation chain."""
import json

from .accuracy_repair import qa_messages
from .data import digest
from .hitab import public_structure
from .representation import answer_arm


def matrix_messages(sample, rows, *, ordered=False):
    messages = qa_messages(sample, rows, 'table')
    payload = json.loads(messages[1]['content'])
    table = sample['table']
    values = [r['values'] for r in payload['evidence']['rows']]
    ids = [r['row_id'] for r in rows]
    if not values or ids != [f'r{i}' for i in range(len(table['rows']))] or values != table['rows']:
        raise ValueError('Recovery requires the complete ordered matrix')
    matrix = {'rows': values}
    if sample['dataset'] == 'hitab':
        meta = sample['_hitab']
        width = meta['raw_width']
        if len(values) != meta['raw_height'] or any(len(r) != width + 2 for r in values):
            raise ValueError('Unexpected hierarchy dimensions')
        matrix['rows'] = [r[:width] for r in values]
        matrix['merged_ranges'] = [r['range'] for r in public_structure(sample)['merged_regions']]
        messages[0]['content'] += (
            '\nRows include the original header cells. Merged ranges are zero-based inclusive '
            '[first row,last row,first column,last column]. Read their top-left label across '
            'the range. Blanks are not zeros. Keep repeated answers in question order.')
    else:
        matrix['headers'] = table['headers']
    payload['evidence'] = matrix
    if ordered:
        if sample['dataset'] != 'fetaqa':
            raise ValueError('Order diagnostic requires FeTaQA')
        from .ordered_evidence import order_witnesses, linked_values
        links = linked_values(table, sample['question'])
        if links:
            payload['source_links'] = links
            messages[0]['content'] += (
                '\nFor each requested value check the entity in its own row. '
                'Season spans give start and end years. For departures report the final season '
                'and distinguish its end from an explicitly recorded departure date.')
        witnesses = order_witnesses(table)
        if witnesses:
            payload['observed_orders'] = witnesses
            messages[0]['content'] += (
                '\nRows and columns start at zero. Use the requested column and read names '
                'from the same rows. Each order covers observed numeric values only. '
                'Check missing rows and totals separately.')
    messages[1]['content'] = json.dumps(payload, ensure_ascii=False, separators=(',', ':'), allow_nan=False)
    return messages


def recover(sample, prep, model, config, *, ordered=False):
    if (prep['status'] != 'failed' or prep['id'] != sample['id']
            or prep['dataset'] != sample['dataset'] or not prep['failure']):
        raise ValueError('Only matched preparation failures can trigger recovery')
    recovery = dict(prep, status='prepared', operations=[{'op': 'abstract'}], failure=None)
    result = answer_arm(sample, recovery, {}, 'table', model, config,
                        message_builder=lambda _, rows, arm: matrix_messages(sample, rows, ordered=ordered))
    result.update(method='ordered-recovery-v1' if ordered else 'source-matrix-recovery-v1', failed_plan=digest(prep),
                  original_failure=prep['failure'], recovery_operations=recovery['operations'])
    return result
