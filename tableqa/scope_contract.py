"""独立候选：分组范围对照与完整回答约束，不增加公开操作或自动改计划。"""
import json

from .component_messages import dump
from .data import digest
from .r2_policy_messages import plan_messages as base_plan, qa_messages as base_qa, method_spec as base_spec

PLAN_CONTRACT = '''
Scope contrasts using synthetic columns Year=c0, Team=c1, Record=c2:
First retain all requested teams with one in filter on c1.
For "the combined overall record across Cedar and Pine", groupby uses by:[].
For "the separate record for each of Cedar and Pine", groupby uses by:["c1"].
Do not substitute one group's record for a combined total. Use the declared
wins/losses components, never sum the compound strings directly. These are
scope examples only: bind actual columns and all requested entities from state.
No standalone derive or fifth operation is allowed.
'''

QA_CONTRACT = '''
Check every requested part before returning the answer. Preserve the supplied
entity associations, dates and all requested groups. A group's record is not a
combined career total. Use a supplied appropriate subtotal when available.
Synthetic example only: evidence has seasons=2, wins=9 and losses=3, with no
draws. For "How many seasons, what record and winning percentage?", a complete
answer is "Two seasons, a 9–3 record and a 75% winning percentage."
Use actual evidence values, not the example numbers. If draws or a different
denominator make a percentage ambiguous, do not guess its definition.
If the evidence cannot support a requested part, explicitly say so instead of
inventing that part. Dates alone do not directly answer a requested season count.
'''


def method_spec():
    value = {'method': 'r2-scope-and-coverage-contract-cpu-v1', 'parent': base_spec('source_rows'),
             'plan_contract': digest(PLAN_CONTRACT), 'qa_contract': digest(QA_CONTRACT),
             'initial_serialization': 'lossless compact JSON', 'public_operations': 4,
             'automatic_plan_changes': False, 'qa_contract_applies': 'explicit component plans only'}
    return {**value, 'method_hash': digest(value)}


def plan_messages(sample):
    """继承全部R2规则和显式状态；压缩JSON空白以补偿对照例的预算。"""
    messages = base_plan(sample)
    messages[0]['content'] += PLAN_CONTRACT
    messages[1]['content'] = dump(json.loads(messages[1]['content']))
    return messages


def qa_messages(sample, operations):
    """仅对现有分量结果增加回答约束，原结果/来源和非分量提示保持不变。"""
    messages, trace = base_qa(sample, operations, 'source_rows')
    payload = json.loads(messages[1]['content'])
    if any('component' in c for c in payload.get('computations', [])):
        messages[0]['content'] += QA_CONTRACT
    return messages, trace
