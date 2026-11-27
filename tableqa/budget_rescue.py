"""HiTab输入预算救援：只在原提示必然超限、替代提示可容纳时切换。

路由只读取公开样本和真实tokenizer长度，不读取答案、旧分数或模型置信度。
不改变预算内路径，不扩展四类操作，不增加全题一次修复预算。
"""
from .core import TableState
from .data import digest
from .hitab_pipeline import plan_messages, prepare as base_prepare, answer as base_answer, identity as base_identity
from .hitab_teacher_context import compress_messages, prepare as compact_prepare, identity as compact_identity
from .inference import public, system_prompt, context
from .operation_language import FOUR_TYPES

METHOD = 'hitab-pre-generation-budget-rescue-v1'


def initial_messages(sample, cfg):
    """与predict_row_qa首轮相同的纯消息构造，不进行模拟或真实生成。"""
    if sample.get('dataset') != 'hitab':
        raise ValueError('Budget rescue currently supports HiTab only')
    visible = public(sample)
    state = TableState.from_table(visible['table'])
    raw = [{'role': 'system', 'content': system_prompt(cfg.mode, cfg.typed_quantities,
            cfg.semantic_extract, cfg.tool_demonstrations, FOUR_TYPES)},
           {'role': 'user', 'content': context(visible, state, [], cfg.mode, cfg.compact,
            cfg.evidence, cfg.max_block, readable_evidence=cfg.readable_evidence,
            operation_protocol=FOUR_TYPES)}]
    return plan_messages(sample, raw)


def decide(original_tokens, compact_tokens, limit=3584):
    """边界可测：等于预算保留原路径；两者都超限不掩盖失败。"""
    if any(type(v) is not int or v < 0 for v in (original_tokens, compact_tokens)):
        raise ValueError('Nonnegative integer token counts required')
    if type(limit) is not int or limit <= 0:
        raise ValueError('Positive integer input limit required')
    return 'compact' if original_tokens > limit >= compact_tokens else 'baseline'


def route(sample, cfg, tokenizer, limit=3584):
    """整条链在首轮前选定一条路径，不能在反馈阶段混用两个旧缓存。"""
    original = initial_messages(sample, cfg)
    count = lambda messages: len(tokenizer.apply_chat_template(messages, tokenize=True, add_generation_prompt=True))
    old = count(original)
    # 预算内时完全不触碰另一套提示，避免引入先前观察到的整体退分。
    alternative = compress_messages(original, sample['_hitab']['raw_width']) if old > limit else None
    short = count(alternative) if alternative is not None else old
    branch = decide(old, short, limit)
    return {'branch': branch, 'original_tokens': old, 'compact_tokens': short,
            'limit': limit, 'selection_uses_reference': False,
            'original_messages_hash': digest(original),
            'selected_messages_hash': digest(alternative if branch == 'compact' else original)}


def identity(cfg):
    return {'method': METHOD, 'baseline': base_identity(cfg), 'alternative': compact_identity(cfg),
            'selection': 'original_input_tokens > limit >= alternative_input_tokens',
            'branch_fixed_for_whole_chain': True, 'answer_based_routing': False,
            'new_operations': False, 'extra_repairs': 0}


def prepare(sample, model, cfg, tokenizer, limit=3584):
    choice = route(sample, cfg, tokenizer, limit)
    function = compact_prepare if choice['branch'] == 'compact' else base_prepare
    result = function(sample, model, cfg)
    if digest(result['generation_trace'][0]['messages']) != choice['selected_messages_hash']:
        raise ValueError('Actual first messages differ from pre-generation routing')
    result.update(method=METHOD, method_hash=digest(identity(cfg)), budget_route=choice)
    return result


def answer(sample, preparation, model, cfg):
    result = base_answer(sample, preparation, model, cfg)
    result.update(method=METHOD, method_hash=digest(identity(cfg)),
                  budget_route=preparation['budget_route'])
    return result
