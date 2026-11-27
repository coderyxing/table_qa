"""完整R2加显式混合长度参数的独立CPU版本，旧候选协议不自动升级。"""
from .component_chain import MIXED_METHOD
from .component_messages import qa_messages as component_qa
from .data import digest
from .r2_messages import plan_messages as r2_plan, qa_messages as r2_qa, method_spec as r2_spec
from .r2_legacy_prompts import QA_SYSTEM

METHOD = 'r2-mixed-component-messages-cpu-v1'
EXTENSION = '''
Declared extension within Groupby_or_sortby_column mode=groupby only:
An aggregate may supply an explicit component, e.g.
{"fn":"sum","column":"c1","as":"wins","component":{"delimiter":"–","allowed_parts":[2,3],"index":0,"label":"wins"}}.
allowed_parts is a sorted unique list drawn from 2 and 3; index is zero-based.
delimiter is a literal -|–|−|:. Every selected cell must be a complete unsigned
integer tuple of an allowed length, with no missing fields, signs or suffixes.
For an absent third component ONLY, missing_value:0 may be explicitly declared
when the question and source semantics justify treating its absence as zero.
Without that declaration an absent component fails. Null/N/A/incomplete cells
always fail. Declared zeros are not copied source text. sum/mean/min/max only.
The program cannot certify component meaning, zero assumptions or row scope.
Keep all question parts and provenance; do not aggregate when separate years,
entities or descriptive details are requested. Exclude duplicate subtotals by
an explicit correct selection, or use a suitable existing subtotal directly.
If no justified computation is possible, retain original evidence for QA.
Still only four public operation types, at most 8 steps, ending with
Generate_key_rows_abstract. No new standalone operation or model summaries.
repair_feedback requests corrected complete JSON; step is zero-based.
'''


def method_spec():
    value = {'method': METHOD, 'r2': r2_spec(), 'chain_method': MIXED_METHOD,
             'component_schema': 'mixed-v1', 'plan_extension': digest(EXTENSION),
             'qa_system': digest(QA_SYSTEM), 'noncomponent_qa': 'exact restored R2 messages',
             'missing_values': 'explicit integer zero only; no copied character claim'}
    return {**value, 'method_hash': digest(value)}


def plan_messages(sample):
    messages = r2_plan(sample)
    messages[0]['content'] += EXTENSION
    return messages


def qa_messages(sample, operations):
    """独立版本重放；无分量参数时保持原R2，缺失声明行显式传给QA。"""
    r2_plan(sample)
    extended = isinstance(operations, list) and any(
        isinstance(op, dict) and isinstance(op.get('aggregations'), list)
        and any(isinstance(a, dict) and 'component' in a for a in op['aggregations'])
        for op in operations)
    if not extended:
        return r2_qa(sample, operations)
    messages, trace = component_qa(sample, operations, component_schema='mixed-v1')
    messages[0]['content'] = QA_SYSTEM
    return messages, trace
