"""独立候选：在一次共享修复预算内复核可执行但可能违背题意的计划。

模型仍只选择四类操作和参数，程序从完整原表重新执行。第二遍不是
人工审核或正确性证明；不改默认R2、不读取参考答案、不批准训练链。
已有有效计划是事务备份，复核输出非法时保留原计划并明确记账失败。
"""
from copy import deepcopy
from dataclasses import asdict
import json
from time import perf_counter

from .accuracy_repair import transform_plan, spec as original_spec, answer as original_answer
from .core import TableState, run_plan, ExecutionError
from .data import digest
from .inference import public, context, system_prompt, parse
from .operation_language import FOUR_TYPES, ROW_SYSTEM, encode_operations, decode_operations
from .representation import finish_metrics, failure_record
from .row_abstracts import CallLedger, source_rows
from .serialization import array_view, restore_view

METHOD = 'semantic-plan-revision-shared-budget-v1'
INPUT_LIMIT = 3584

# 只在本候选中说明当前无模型摘要；历史公开协议和已冻结提示不改。
REVIEW_SYSTEM = ROW_SYSTEM.replace(
    'This finishes table preparation and requests textual descriptions for EVERY retained row and column.',
    'This finishes preparation and passes every retained row and column to QA.').replace(
    'A separate row-description stage follows execution.', 'No generated row descriptions are used.').replace(
    'Do not delete needed columns or rows merely to shorten the descriptions.',
    'Keep all rows and columns needed to answer the question.') + '''
Reconsider the supplied executable proposal against the question and the FULL original table.
Execution success does not prove the requested conditions were applied. Check the intended
candidate population before comparisons, column meanings, literal values versus their meanings,
time/units, aggregation population, missing/total rows and ties. Use only facts in the question
and supplied table. Do not infer missing nationalities or silently reinterpret compound numbers.
Return a complete replacement plan from the ORIGINAL state, not a continuation of the proposal.
Return the same operations if the evidence is already adequate. If a relation cannot safely be
computed by these operations, preserve its needed source evidence for QA instead of inventing
an operation or discarding comparison objects. Preserve legal complex solutions and ordering
information. Do not return an answer, verdict, commentary or row descriptions: only operations.
'''


def method_spec(cfg):
    """同时绑定原QA、复核提示、确定性路由和全题共享预算。"""
    return {'method': METHOD, 'original_qa': original_spec('R2', cfg),
            'revision_prompt_hash': digest(REVIEW_SYSTEM), 'input_limit': INPUT_LIMIT,
            'operation_protocol': FOUR_TYPES, 'max_revision_calls': 1,
            'revision_consumes_shared_repair': True, 'invalid_revision': 'retain_committed_original',
            'semantic_correctness_proven': False, 'model_summaries': False}


def _parent(sample, preparation, cfg):
    """拒绝陈旧/冒名来源及重复复核；成功来源必须真实重放一致。

    首轮R2消息包含原问题和表格，可绑定来源而不把reference放进在线
    身份。改标签不会改变本函数行为，改题面/原表则不能沿用旧计划。
    """
    if (sample.get('dataset') not in ('wikitq', 'tabfact') or cfg.mode != 'A4'
            or cfg.operation_protocol != FOUR_TYPES or cfg.max_repairs != 1 or cfg.max_operations != 8):
        raise ValueError('Revision prototype requires WikiTQ/TabFact A4 four-types-v2 with one shared repair')
    if preparation.get('revision_protocol'):
        raise ValueError('A preparation may be revised at most once')
    if ((preparation.get('dataset'), preparation.get('id')) != (sample['dataset'], sample['id'])
            or preparation.get('operation_protocol') != FOUR_TYPES
            or preparation.get('inference_settings') != asdict(cfg)):
        raise ValueError('Original preparation identity/settings differ')
    x = public(sample); initial = TableState.from_table(x['table'])
    messages = [{'role': 'system', 'content': system_prompt(cfg.mode, cfg.typed_quantities,
                  cfg.semantic_extract, cfg.tool_demonstrations, FOUR_TYPES)},
                {'role': 'user', 'content': context(x, initial, [], cfg.mode, cfg.compact, cfg.evidence,
                  cfg.max_block, readable_evidence=cfg.readable_evidence, operation_protocol=FOUR_TYPES)}]
    expected = transform_plan(x, messages, 'R2')
    if not preparation.get('generation_trace') or preparation['generation_trace'][0]['messages'] != expected:
        raise ValueError('Original R2 source prompt differs')
    repairs = preparation['metrics']['repairs']
    if type(repairs) is not int or repairs not in (0, 1):
        raise ValueError('Invalid original repair count')
    if preparation['status'] == 'prepared':
        operations = preparation['operations']
        if encode_operations(operations, FOUR_TYPES) != preparation['operation_chain']:
            raise ValueError('Original public and executed chains differ')
        state, trace = run_plan(initial, operations, dependency=cfg.dependency, evidence=cfg.evidence)
        if (not state.abstracts_ready or state.answered or trace != preparation['trace']
                or (sorted(state.evidence) if cfg.evidence else []) != preparation['evidence']):
            raise ValueError('Original executed state/trace differs')
        return x, initial, state
    if preparation['status'] != 'failed': raise ValueError('Unknown original preparation status')
    return x, initial, None


def review_messages(x, initial, state, preparation):
    """紧凑但可逆地传完整原表；只附程序统计的结果形状，不复制整表两次。"""
    original = initial.view(x['table']['headers']); encoded = array_view(original)
    if restore_view(encoded) != original: raise ValueError('Revision serialization changed source data')
    payload = {'phase': 'plan_revision', 'task': x['task'], 'question': x['question'],
               'title': x.get('title', ''), 'original_state': encoded,
               'proposal': deepcopy(preparation['operation_chain']),
               'executed_result_shape': {'rows': len(state.rows), 'columns': list(state.columns)},
               'instruction': 'Re-evaluate the whole proposal. Return only a complete operations list.'}
    return [{'role': 'system', 'content': REVIEW_SYSTEM},
            {'role': 'user', 'content': json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(',', ':'))}]


def route(sample, preparation, cfg, tokenizer):
    """只按状态、剩余预算和真实token数决定是否复核，不按答案或人工标签。"""
    x, initial, state = _parent(sample, preparation, cfg)
    result = {'parent_preparation_hash': digest(preparation), 'public_source_hash': digest(x),
              'method_hash': digest(method_spec(cfg)), 'input_tokens': None, 'messages': None}
    if preparation['status'] != 'prepared': return {**result, 'decision': 'skip_original_failure'}
    if preparation['metrics']['repairs'] == 1: return {**result, 'decision': 'skip_used_budget'}
    messages = review_messages(x, initial, state, preparation)
    tokens = len(tokenizer.apply_chat_template(messages, tokenize=True, add_generation_prompt=True))
    return {**result, 'decision': 'review' if tokens <= INPUT_LIMIT else 'skip_context',
            'input_tokens': tokens, 'messages': messages}


def _merge_metrics(original, revision, operation_count):
    """合并真实调用/未知token与阶段计数，不能把失败后端的未知成本写零。"""
    result = deepcopy(original)
    for key in ('model_calls', 'repairs', 'input_tokens', 'output_tokens', 'cache_hits', 'model_seconds',
                'execute_seconds', 'verify_seconds', 'preprocess_seconds', 'total_seconds',
                'input_context_overflow', 'output_limit_hits'):
        a, b = original.get(key), revision.get(key)
        result[key] = a + b if a is not None and b is not None else None
    for key in ('phase_calls', 'phase_model_seconds'):
        result[key] = dict(original.get(key, {}))
        for phase, value in revision[key].items(): result[key][phase] = result[key].get(phase, 0) + value
    result['operation_count'] = operation_count
    return result


def revise(sample, preparation, model, cfg, tokenizer):
    """一次可回滚的计划替换；复核失败不删除题目，也不重新给QA修复名额。

    只从原始状态执行模型给出的替换链，不把它接在旧终止状态后。旧
    计划及其成本保留为父来源；semantic_verification始终未证明。
    """
    start = perf_counter(); decision = route(sample, preparation, cfg, tokenizer)
    result = deepcopy(preparation)
    result.update(revision_protocol=METHOD, training_approved=False, semantic_verification='not_proven')
    info = {k: v for k, v in decision.items() if k != 'messages'}
    info.update(review_attempts=0, failure=None, qa_view_changed=False, teacher_chain_approved=False)
    result['plan_revision'] = info
    if decision['decision'] != 'review': return result
    ledger = CallLedger(model); ledger.metrics['preprocess_seconds'] = perf_counter() - start
    # 该第二次规划即消耗原唯一修复名额，即使输出与旧计划相同或不合法。
    ledger.metrics['repairs'] = 1; info['review_attempts'] = 1
    try:
        response, entry = ledger.call(decision['messages'], 'plan_revision')
        checked = perf_counter()
        try:
            value = parse(response['text'])
            if set(value) != {'operations'}: raise ExecutionError('Revision must contain only operations')
            operations = decode_operations(value['operations'], FOUR_TYPES)
            if len(operations) > cfg.max_operations or not operations or operations[-1]['op'] != 'abstract':
                raise ExecutionError('Revision must be a complete bounded preparation')
            if any(op.get('requires_feedback') for op in operations[1:]):
                raise ExecutionError('Feedback-dependent revision must not cross an execution boundary')
        finally:
            ledger.metrics['verify_seconds'] += perf_counter() - checked
        x = public(sample); began = perf_counter()
        try:
            state, trace = run_plan(TableState.from_table(x['table']), operations,
                                    dependency=cfg.dependency, evidence=cfg.evidence)
        finally:
            ledger.metrics['execute_seconds'] += perf_counter() - began
        if not state.abstracts_ready or state.answered: raise ExecutionError('Invalid revised evidence boundary')
        began = perf_counter()
        try:
            old_state, _ = run_plan(TableState.from_table(x['table']), preparation['operations'],
                                    dependency=cfg.dependency, evidence=cfg.evidence)
        finally:
            ledger.metrics['execute_seconds'] += perf_counter() - began
        info['qa_view_changed'] = source_rows(x, state, operations) != source_rows(x, old_state, preparation['operations'])
        info['decision'] = 'unchanged' if operations == preparation['operations'] else 'revised'
        result.update(operations=operations, operation_chain=encode_operations(operations, FOUR_TYPES),
                      trace=trace, evidence=sorted(state.evidence) if cfg.evidence else [])
        entry['accepted'] = True
    except (ExecutionError, ValueError, KeyError, TypeError, RuntimeError, OSError, StopIteration) as exc:
        info.update(decision='review_failed_retain_original', failure=failure_record(exc))
        if ledger.trace and ledger.trace[-1]['response'] is not None:
            ledger.trace[-1]['error'] = str(exc)
        from .models import ContextLimitError
        ledger.metrics['input_context_overflow'] += int(isinstance(exc, ContextLimitError))
    metrics = finish_metrics(ledger, start)
    result['metrics'] = _merge_metrics(preparation['metrics'], metrics, len(result['operations']))
    result['generation_trace'] = deepcopy(preparation['generation_trace']) + ledger.trace
    result['responses'] = deepcopy(preparation['responses']) + ledger.responses
    info['metrics'] = metrics
    return result


def answer(sample, preparation, model, cfg):
    """QA提示仍为原R2，使用已经扣除复核的共享预算，方法标识单独绑定。"""
    if preparation.get('revision_protocol') != METHOD: raise ValueError('Expected a revision result')
    if preparation['plan_revision']['method_hash'] != digest(method_spec(cfg)):
        raise ValueError('Revision and QA configurations differ')
    result = original_answer(sample, preparation, model, cfg, 'R2')
    result.update(method=METHOD, method_hash=digest(method_spec(cfg)), training_approved=False,
                  teacher_chain_approved=False)
    return result
