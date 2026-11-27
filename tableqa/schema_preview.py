"""仅用于原输入超限的HiTab规划候选：模型看小视图，执行器仍用完整表。

这是明确的信息受限视图，不声称提示可逆或无损。所有列/稳定ID保留，
可见行只作样例；不添加探查操作，不改第四章，不把答案/标注用于选择。
"""
from copy import deepcopy
import json

from .budget_rescue import initial_messages
from .data import digest
from .hitab_serialization import dump
from .hitab_coordinates import compact
from .hitab_pipeline import plan_messages as full_plan_messages, identity as base_identity
from .row_abstracts import predict_row_qa
from .accuracy import repair_feedback

METHOD = 'hitab-overflow-schema-preview-v1'
RULE = '''The state below is a PREVIEW, not the full executor state. Omitted rows still exist.
All four operations execute against the FULL current table, including omitted rows.
Use groupby count to count actual records; never use the number of displayed rows as a total.
All current columns and IDs are retained. Do not infer absent values from this preview.
'''


def preview_messages(messages, width, maximum_rows):
    """只裁剪模型视图，保留表头、原坐标及明确的全量范围说明。

    固定取头尾样例，不按问题答案/标注选行；原messages与样本不可变。
    层次合并信息只保留与展示原格相交的区域，锚点仍是公开原表值。
    """
    if type(maximum_rows) is not int or maximum_rows < 0:
        raise ValueError('Nonnegative preview row limit required')
    result = deepcopy(messages);payload = json.loads(result[1]['content'])
    state = payload['state'];total = len(state['rows'])
    indices = list(range(total))
    if total > maximum_rows:
        left = (maximum_rows+1)//2;right = maximum_rows//2
        indices = list(range(left)) + (list(range(total-right, total)) if right else [])
    state['rows'] = [state['rows'][i] for i in indices]
    state['row_ids'] = [state['row_ids'][i] for i in indices]
    payload['view_scope'] = {'kind': 'preview_only', 'full_executor_row_count': total,
                             'visible_row_count': len(indices), 'omitted_row_count': total-len(indices),
                             'operation_scope': 'full current executor state, not just displayed rows',
                             'sampling': 'fixed first and last positions; not answer-based'}
    raw_rows = {int(r[1:]) for r in state['row_ids'] if r.startswith('r') and r[1:].isdigit()}
    raw_columns = {int(c[1:]) for c in state['columns']
                   if c.startswith('c') and c[1:].isdigit() and int(c[1:]) < width}
    if len(raw_rows) == len(state['row_ids']):
        structure = payload['hierarchical_structure']
        structure['merged_regions'] = [r for r in structure['merged_regions']
            if any(r['range'][0] <= row <= r['range'][1] for row in raw_rows)
            and any(r['range'][2] <= col <= r['range'][3] for col in raw_columns)]
    result[0]['content'] += '\n'+RULE
    result[1]['content'] = dump(compact(payload, width))
    return result


def choose(sample, cfg, tokenizer, limit=3584):
    """预算内不使用此候选。只按输入长度挑可容纳的最大固定预览。"""
    if type(limit) is not int or limit <= 0:
        raise ValueError('Positive integer input limit required')
    full = initial_messages(sample, cfg)
    count = lambda m: len(tokenizer.apply_chat_template(m, tokenize=True, add_generation_prompt=True))
    original = count(full)
    result = {'method': METHOD, 'original_tokens': original, 'limit': limit,
              'maximum_rows': None, 'selected_tokens': original, 'answer_based_selection': False}
    if original <= limit:
        result['action'] = 'keep_original'
        return result
    for n in (4, 2, 0):
        alternative = preview_messages(full, sample['_hitab']['raw_width'], n)
        length = count(alternative)
        if length <= limit:
            result.update(action='preview', maximum_rows=n, selected_tokens=length,
                          selected_messages_hash=digest(alternative))
            return result
    result['action'] = 'still_over_budget'
    return result


def prepare(sample, model, cfg, maximum_rows):
    """完整样本进入TableState；仅在Ledger记消息前构造预览。

    调用者必须先根据公开预算冻结maximum_rows。本入口不偷偷回退或重试
    另一条计划，也不更改原始表的行域与执行器。
    """
    value = predict_row_qa(sample, model, cfg, preparation_only=True,
        prompt_transform=lambda _visible, messages: preview_messages(
            full_plan_messages(sample, messages), sample['_hitab']['raw_width'], maximum_rows),
        feedback_builder=repair_feedback)
    value.update(method=METHOD, view_row_limit=maximum_rows,
                 method_hash=digest({'method': METHOD, 'base': base_identity(cfg),
                                     'maximum_rows': maximum_rows, 'rule': RULE,
                                     'sampling': 'fixed first and last positions'}))
    return value
