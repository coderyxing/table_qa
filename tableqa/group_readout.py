"""Expose counted groups before a terminal selection with their row provenance."""
import json

from .accuracy import repair_feedback
from .accuracy_repair import ARMS, qa_messages
from .representation import answer_arm, restored_rows
from .row_abstracts import dump


def counted_scope(sample, plan):
    if plan['id'] != sample['id'] or plan['dataset'] != sample['dataset']:
        raise ValueError('Wrong plan source')
    ops = plan['operations']
    if (plan['status'] != 'prepared' or len(ops) < 3 or ops[-1] != {'op':'abstract'}
            or ops[-2]['op'] != 'select' or ops[-3]['op'] != 'group_aggregate'
            or any(op['op'] not in ('project','sort','filter') for op in ops[:-3])):
        return None
    agg = ops[-3]['aggregations']
    if len(agg) != 1 or agg[0]['fn'] != 'count':
        return None
    def replay(prefix):
        return restored_rows(sample, dict(plan, operations=prefix + [ops[-1]]))
    selected = restored_rows(sample, plan)
    groups = replay(ops[:-2])
    if not selected or len(selected) >= len(groups):
        return None
    original = replay(ops[:-3])
    domain = [row['row_id'] for row in original]
    members = set()
    records = []
    for group in groups:
        sources = {c.split(':')[0] for c in group['source_cells']}
        values = {f['column']:f['value'] for f in group['fields']}
        if not sources or sources & members or len(sources) != values[agg[0]['as']]:
            raise ValueError('Count cannot be certified by distinct source rows')
        members.update(sources)
        records.append(dict(group=group['row_id'], values=values,
                            source_rows=[r for r in domain if r in sources]))
    if members != set(domain) or len(domain) != len(members) or any(r not in groups for r in selected):
        raise ValueError('Incomplete group coverage')
    return dict(group_by=ops[-3]['by'], count_column=agg[0]['as'], input_rows=domain,
                group_count=len(groups), groups=records, selected=[r['row_id'] for r in selected])


def answer_counted(sample, plan, model, config):
    scope = counted_scope(sample, plan)
    if scope is None or sample['dataset'] not in ('tabfact', 'wikitq'):
        raise ValueError('No eligible count selection')

    def messages(public_sample, rows, arm):
        base = qa_messages(public_sample, rows, arm)
        payload = json.loads(base[1]['content'])
        payload['before_selection'] = scope
        base[0]['content'] += (
            '\nBefore selection, group_count counts distinct groups in input_rows. '
            'Each group has its own count of source rows. Use the quantity requested. '
            'Earlier filters may have limited the input rows.')
        base[1]['content'] = dump(payload)
        return base

    result = answer_arm(sample, plan, {}, ARMS[sample['dataset']], model, config,
                        message_builder=messages, feedback_builder=repair_feedback)
    result.update(method='counted-scope-v1', counted_scope=scope)
    return result
