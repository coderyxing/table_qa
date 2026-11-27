"""把当前R2教师管线接入S0/S1/S2蒸馏；不混用旧AB/ABC训练提示。

仅导出已通过来源、官方弱筛和条件审核的train轨迹。FeTaQA仍须两位
独立真人审核，不因换训练入口而降低门槛。此模块本身不扩大采集或训练。
"""
from copy import deepcopy
import json

from .accuracy import ARMS
from .accuracy_repair import prepare, spec, qa_messages, official_qa_record
from .accuracy_training import validate_training_source, TrainingSourceError
from .core import TableState, run_plan
from .data import digest
from .inference import public
from .models import ReplayModel
from .operation_language import FOUR_TYPES, ROW_SYSTEM, encode_operations
from .optimization import optimize_operations, verify_subsequence_rewrite
from .row_abstracts import source_rows

METHOD = 'r2-verified-chain-distillation-v1'


def teacher_identity(sample, cfg):
    value = spec('R2', cfg)
    if sample['dataset'] == 'fetaqa':
        value = {**value, 'public_context_protocol': 'fetaqa-page-section-v1'}
    return digest(value)


def records(sample, preparation, prediction, review, cfg, group, official_score=None):
    """先过旧门槛，再用真实R2推理路径重新编译监督目标。

    修复后的正确链可以重编译到首轮输入，但不能把执行中间反馈依赖
    偷塞进不能一次执行的目标；编译失败明确拒绝。压缩还须保留逐字QA证据。
    """
    if cfg.operation_protocol != FOUR_TYPES:
        raise ValueError('R2 distillation only accepts the original four-types-v2 protocol')
    if group not in ('S0', 'S1', 'S2') or sample['dataset'] not in ARMS:
        raise ValueError('R2 distillation requires a supported dataset and S0/S1/S2 group')
    if prediction.get('method_hash') != teacher_identity(sample, cfg):
        raise ValueError('Teacher prediction does not belong to this R2 prompt protocol')
    validate_training_source(sample, preparation, prediction, review, official_score)
    replayed_state, replayed_trace = run_plan(TableState.from_table(public(sample)['table']),
                                            preparation['operations'], evidence=cfg.evidence)
    if replayed_trace != preparation['trace'] or sorted(replayed_state.evidence) != preparation['evidence']:
        raise TrainingSourceError('teacher_trace_changed', 'Reviewed trace differs from actual execution')
    identity = digest({'method': METHOD, 'teacher': spec('R2', cfg), 'group': group,
                       'dataset': sample['dataset'], 'arm': ARMS[sample['dataset']],
                       'operation_prompt_hash': digest(ROW_SYSTEM),
                       'public_context_protocol': 'fetaqa-page-section-v1' if sample['dataset']=='fetaqa' else None})
    metadata = {'research_method': 'accuracy-no-summary-v1', 'distillation_method': METHOD,
                'training_method_hash': identity, 'operation_protocol': FOUR_TYPES,
                'source_review_hash': digest(review), 'source_sample_hash': digest(sample),
                'training_approved': True, 'group': group, 'model_summaries': False}
    if group == 'S0':
        return [{**official_qa_record(sample, cfg), **metadata, 'teacher_chain_supervision': False}]
    visible = public(sample);initial = TableState.from_table(visible['table'])
    operations = deepcopy(preparation['operations'])
    if group == 'S2':
        candidate, _ = optimize_operations(initial, operations, preserve_kinds=('abstract',))
        verify_subsequence_rewrite(initial, operations, candidate)
        before, _ = run_plan(initial, operations);after, _ = run_plan(initial, candidate)
        if source_rows(visible, before, operations) == source_rows(visible, after, candidate):
            operations = candidate
    target = {'operations': encode_operations(operations, FOUR_TYPES)}
    compiled = prepare(sample, ReplayModel([target]), cfg, 'R2')
    if compiled['status'] != 'prepared' or compiled['operations'] != operations:
        raise TrainingSourceError('not_single_block_compilable', 'Reviewed operations cannot compile as an initial R2 target')
    state, _ = run_plan(initial, operations)
    expected_state, _ = run_plan(initial, preparation['operations'])
    rows = source_rows(visible, state, operations)
    if rows != source_rows(visible, expected_state, preparation['operations']):
        raise TrainingSourceError('qa_evidence_changed', 'Compression changed the QA evidence')
    messages = qa_messages(visible, rows, ARMS[sample['dataset']])
    if messages != prediction['initial_messages']:
        raise TrainingSourceError('qa_prompt_changed', 'Reviewed teacher and requested QA prompt differ')
    def make(stage, inputs, value):
        return {'id': sample['id'], 'dataset': sample['dataset'], 'split': 'train',
                'kind': 'block' if stage == 'plan' else 'answer', 'stage': stage,
                'messages': inputs, 'target': json.dumps(value, ensure_ascii=False, allow_nan=False),
                'teacher_chain_supervision': True, **metadata}
    return [make('plan', compiled['generation_trace'][0]['messages'], target),
            make('qa', messages, {'answer': prediction['answer']})]
