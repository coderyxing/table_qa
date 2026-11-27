"""为已审阅的执行后证据生成独立QA监督，不导出教师操作链。

旧QA答错不必淘汰一个正确的证据视图：答案标签来自官方train，计划
语义和证据充分性另行审核。此入口不改变S1/S2弱筛、70%扩采门槛或
FeTaQA真人审核要求；当前仅支持WikiTQ/TabFact，不自动启动训练。
"""
import json

from .accuracy import ARMS
from .accuracy_repair import qa_messages
from .accuracy_training import TrainingSourceError
from .core import TableState, run_plan
from .data import digest
from .inference import public
from .operation_language import FOUR_TYPES, encode_operations
from .row_abstracts import source_rows, validate_answer

METHOD = 'reviewed-executed-qa-only-v1'
CHECKS = ('plan_semantics_valid', 'evidence_sufficient', 'official_target_supported')


def source_view(sample, preparation):
    """重放实际计划并重建线上QA消息；绝不在输入里拼接官方答案。

    表示方式直接复用R2线上函数。审核对象绑定完整原表、原计划、实际
    可见消息及离线target；其中任一对象改变，旧审核都必须失效。
    """
    if sample.get('split') != 'train' or sample.get('dataset') not in ('wikitq', 'tabfact'):
        raise TrainingSourceError('source_not_supported', 'Only WikiTQ/TabFact train sources are supported')
    if ((preparation.get('dataset'), preparation.get('id')) != (sample['dataset'], sample['id'])
            or preparation.get('status') != 'prepared' or preparation.get('operation_protocol') != FOUR_TYPES):
        raise TrainingSourceError('preparation_invalid', 'Completed matching four-types-v2 preparation required')
    operations = preparation['operations']
    if encode_operations(operations, FOUR_TYPES) != preparation['operation_chain']:
        raise TrainingSourceError('public_chain_changed', 'Public and executed preparation operations differ')
    visible = public(sample)
    state, trace = run_plan(TableState.from_table(visible['table']), operations)
    if (not state.abstracts_ready or state.answered or trace != preparation['trace']
            or sorted(state.evidence) != preparation['evidence']):
        raise TrainingSourceError('execution_changed', 'Source trace or completed evidence boundary differs')
    messages = qa_messages(visible, source_rows(visible, state, operations), ARMS[sample['dataset']])
    answer = validate_answer({'answer': sample['reference']}, sample['task'])
    target = json.dumps({'answer': answer}, ensure_ascii=False, allow_nan=False)
    identity = {'dataset': sample['dataset'], 'id': sample['id'], 'sample_hash': digest(sample),
                'preparation_hash': digest(preparation), 'qa_messages_hash': digest(messages),
                'official_target_hash': digest(target)}
    return messages, target, identity


def review_template(sample, preparation):
    """生成空白审核，不把重放成功或旧模型命中等同语义通过。"""
    _, _, identity = source_view(sample, preparation)
    return {**identity, 'review_schema': METHOD, 'decision': None,
            'checks': dict.fromkeys(CHECKS), 'reviewer_type': None, 'reviewer_id': None,
            'reason': '', 'teacher_chain_approved': False}


def record(sample, preparation, review):
    """仅导出当前来源的一个答案目标；不访问旧QA输出或其得分。

    需要审阅者明确确认原计划符合题意、可见证据足够以及官方目标受其
    支持。未决/拒绝/陈旧审核全部拒绝。AI审核按AI标记，不冒充人工。
    """
    messages, target, identity = source_view(sample, preparation)
    if not isinstance(review, dict):
        raise TrainingSourceError('review_missing', 'Executed QA semantic review required')
    if review.get('review_schema') != METHOD or any(review.get(k) != v for k, v in identity.items()):
        raise TrainingSourceError('review_stale', 'Executed QA review binding differs')
    checks = review.get('checks')
    if (review.get('teacher_chain_approved') is not False or review.get('decision') != 'accepted'
            or not isinstance(checks, dict) or set(checks) != set(CHECKS)
            or any(checks.get(k) is not True for k in CHECKS)):
        raise TrainingSourceError('review_not_approved', 'Plan, visible evidence and official target must all pass review')
    if (review.get('reviewer_type') not in ('AI', 'human')
            or not isinstance(review.get('reviewer_id'), str) or not review['reviewer_id'].strip()
            or not isinstance(review.get('reason'), str) or not review['reason'].strip()):
        raise TrainingSourceError('reviewer_missing', 'Named and explicitly typed semantic review with reasons required')
    method_hash = digest({'method': METHOD, 'dataset': sample['dataset'], 'operation_protocol': FOUR_TYPES,
                          'qa_system': messages[0], 'arm': ARMS[sample['dataset']]})
    return {'dataset': sample['dataset'], 'id': sample['id'], 'split': 'train', 'kind': 'answer',
            'stage': 'qa', 'group': 'QA_EXECUTED', 'messages': messages, 'target': target,
            'operation_protocol': FOUR_TYPES, 'research_method': 'accuracy-no-summary-v1',
            'training_method_hash': method_hash, 'qa_training_method': METHOD,
            'source_sample_hash': identity['sample_hash'], 'source_preparation_hash': identity['preparation_hash'],
            'source_review_hash': digest(review), 'reviewer_type': review['reviewer_type'],
            'supervision_source': 'official_train_answer_with_reviewed_executed_evidence',
            'teacher_chain_supervision': False, 'teacher_chain_approved': False,
            'model_summaries': False, 'training_approved': True}


def build_records(samples, preparations, reviews):
    """完整覆盖已冻结来源：缺审核直接报错，拒绝/上游失败逐题记录。

    这里不使用旧QA答案是否命中来选来源。返回的接受数是本批QA数据
    验收数，绝不能写回旧教师链的合格率或扩采gate。
    """
    def index(rows, name):
        result = {}
        for row in rows:
            key = row['dataset'], row['id']
            if key in result:
                raise ValueError(f'Duplicate {name} source identity')
            result[key] = row
        return result
    sources = index(samples, 'sample'); plans = index(preparations, 'preparation')
    checked = index(reviews, 'review')
    if not sources or set(sources) != set(plans):
        raise ValueError('Exact source/preparation coverage required')
    if len({key[0] for key in sources}) != 1:
        raise ValueError('Executed QA datasets must be built independently')
    if any(s.get('split') != 'train' or s.get('dataset') not in ('wikitq', 'tabfact') for s in sources.values()):
        raise ValueError('Executed QA build is restricted to supported train sources')
    expected = {key for key in sources if plans[key].get('status') == 'prepared'}
    if set(checked) != expected:
        raise ValueError('Exact prepared-source review coverage required; missing reviews cannot be skipped')
    records = []; outcomes = []
    for key in sorted(sources):
        if plans[key].get('status') != 'prepared':
            outcomes.append({'dataset': key[0], 'id': key[1], 'decision': 'upstream_failed'})
            continue
        try:
            row = record(sources[key], plans[key], checked[key])
        except TrainingSourceError as exc:
            outcomes.append({'dataset': key[0], 'id': key[1], 'decision': 'rejected',
                             'code': exc.code, 'reason': str(exc)})
        else:
            records.append(row)
            outcomes.append({'dataset': key[0], 'id': key[1], 'decision': 'accepted_qa_only'})
    return records, outcomes
