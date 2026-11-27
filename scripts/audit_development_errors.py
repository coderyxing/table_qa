"""仅审计原三集开发轨迹；不加载模型，不读确认集，不修改历史预测。

R2作为当前保留教师的开发诊断，R3/R4仅作同题历史对照。错误的机械
阶段与语义原因分开：执行成功、空证据和标注缺失均不直接证明语义错误。
所有输入都记文件SHA，并逐题核对样本、计划和QA的内容摘要绑定。
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from tableqa.data import digest
from tableqa.core import TableState, run_plan


DATASETS = ('wikitq', 'tabfact', 'fetaqa')
V3 = Path('runs/teacher-contract-v3b-20261116/final-verified')
V4 = Path('runs/teacher-contract-v4-20261116/final-verified')
REPAIR = Path('runs/accuracy-repair-goal-20261113')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def exact_index(rows, dataset, expected_ids):
    """重复、缺项、跨数据集都中止，不能静默减少失败题的分母。"""
    index = {}
    for row in rows:
        require(row['dataset'] == dataset, 'Dataset mismatch')
        require(row['id'] not in index, 'Duplicate question')
        index[row['id']] = row
    require(set(index) == set(expected_ids), 'Incomplete question coverage')
    return index


def category(failure):
    """机械归类不推断题意；无法唯一定位的保留为其他协议错误。"""
    if not failure:
        return None
    text = failure['message'].casefold()
    if failure['type'] == 'ContextLimitError':
        return 'context_limit'
    if 'numeric' in text or 'number' in text:
        return 'numeric_parse_or_type'
    if 'feedback' in text:
        return 'feedback_block_boundary'
    if 'budget' in text:
        return 'operation_budget'
    if 'comparator' in text:
        return 'unsupported_comparator'
    if 'aggregation' in text:
        return 'aggregation_parameters'
    if 'unavailable' in text or 'dependenc' in text:
        return 'column_dependency'
    return 'other_protocol_or_execution'


def observation(sample, prep, prediction, score):
    """保存最终实际QA载荷，而非用累计读取来源冒充最终证据。"""
    require(sample['split'] in {'validation', 'dev'}, 'Only original development allowed')
    require((sample['dataset'], sample['id']) == (prep['dataset'], prep['id']) ==
            (prediction['dataset'], prediction['id']), 'Question identity mismatch')
    require(prediction['common_preparation_hash'] == digest(prep), 'Plan/QA binding mismatch')
    prepared = prep['status'] == 'prepared'
    stage = ('preparation_failure' if not prepared else
             'qa_failure' if prediction['status'] != 'ok' else 'completed')
    messages = prediction.get('initial_messages') or []
    payload = json.loads(messages[1]['content']) if len(messages) > 1 else {}
    evidence = payload.get('evidence', {})
    rows = evidence.get('rows', [])
    flags = []
    if prepared and not rows:
        flags.append('empty_final_evidence')
    for op in prep['operations']:
        # 只标识风险，不宣称按文本比较必然错误：某些ISO日期本来就可排序。
        if op['op'] == 'sort' and op.get('type', 'text') == 'text':
            flags.append('text_sort_requires_semantic_review')
        if op['op'] == 'filter' and op.get('type', 'text') == 'text' and op['cmp'] in {'gt', 'ge', 'lt', 'le'}:
            flags.append('text_inequality_requires_semantic_review')
        if op['op'] == 'group_aggregate' and op.get('by') and any(a['fn'] == 'count' for a in op['aggregations']):
            flags.append('grouped_count_requires_scope_review')
    # FeTaQA保持语料指标；不以与参考逐字不同定义语义错误。
    outcome = ('freeform_unreviewed' if sample['dataset'] == 'fetaqa' else
               'correct' if score == 1 else 'incorrect')
    return {'dataset': sample['dataset'], 'id': sample['id'], 'table_id': sample['table_id'],
            'sample_hash': digest(sample), 'preparation_hash': digest(prep),
            'prediction_hash': digest(prediction), 'stage': stage, 'outcome': outcome,
            'official_score': score, 'preparation_failure': prep.get('failure'),
            'preparation_failure_category': category(prep.get('failure')),
            'qa_failure': prediction.get('failure') if stage == 'qa_failure' else None,
            'flags': sorted(set(flags)), 'question': sample['question'],
            'reference_offline_only': sample['reference'], 'answer': prediction['answer'],
            'operations': prep['operations'], 'final_qa_evidence': evidence,
            'original_rows': len(sample['table']['rows']), 'retained_rows': len(rows) if prepared else None,
            'semantic_primary': 'pending_review', 'semantic_auxiliary': [],
            'human_reviewed': False, 'new_model_inference': False}


def summarize(rows):
    """互斥阶段覆盖总分母；启发式标记允许重叠，单独报告。"""
    return {'n': len(rows), 'stages': dict(Counter(r['stage'] for r in rows)),
            'outcomes': dict(Counter(r['outcome'] for r in rows)),
            'preparation_errors': dict(Counter(r['preparation_failure_category'] for r in rows
                                              if r['stage'] == 'preparation_failure')),
            'completed_incorrect': (None if any(r['dataset'] == 'fetaqa' for r in rows) else
                                    sum(r['stage'] == 'completed' and r['outcome'] == 'incorrect' for r in rows)),
            'empty_evidence_completed': sum('empty_final_evidence' in r['flags'] for r in rows),
            'overlapping_review_flags': dict(Counter(f for r in rows for f in r['flags'])),
            'semantic_review_pending': sum(r['semantic_primary'] == 'pending_review' for r in rows),
            'label_confusion': (dict(Counter(f"reference={r['reference_offline_only']},answer={r['answer']}"
                                            for r in rows)) if rows and rows[0]['dataset'] == 'tabfact' else None)}


def audit(workspace, output):
    """只读固定开发目录；没有自动发现其他划分或恢复实验的行为。"""
    inputs = {}

    def read(path):
        path = workspace / path
        raw = path.read_bytes()
        inputs[str(path.relative_to(workspace)).replace('\\', '/')] = hashlib.sha256(raw).hexdigest()
        if path.suffix == '.jsonl':
            return [json.loads(line) for line in raw.decode('utf-8').splitlines() if line.strip()]
        return json.loads(raw)

    all_rows, groups, replay_counts = [], {}, Counter()
    for ds in DATASETS:
        samples = read(V3 / ds / 'samples.jsonl')
        require(len(samples) == 100, 'Original 100-question development set required')
        ids = [s['id'] for s in samples]
        require(len(set(ids)) == 100, 'Duplicate source question')
        p3, p4 = read(V3 / ds / 'protocol.json'), read(V4 / ds / 'protocol.json')
        report3, report4 = read(V3 / ds / 'report.json'), read(V4 / ds / 'report.json')
        require(report3['passed'] is True and report4['passed'] is True, 'Historical report not verified')
        require(p3['phase'] == p4['phase'] == 'development', 'Wrong protocol phase')
        require(p3['samples_hash'] == p4['samples_hash'] == digest(samples), 'Sample protocol hash mismatch')
        require(read(V4 / ds / 'samples.jsonl') == samples, 'Different comparison questions')
        for variant in ['R2', 'R3', 'R4']:
            root = (V4 if variant == 'R4' else V3) / ds
            arm = 'baseline' if variant == 'R2' else variant
            preds = read(root / arm / 'predictions.jsonl')
            pi = exact_index(preds, ds, ids)
            if variant == 'R2':
                require(digest(preds) == p3['baseline_predictions_hash'], 'Baseline predictions changed')
                historical = 'development-fetaqa-verified' if ds == 'fetaqa' else 'completed-512-artifacts-20261115'
                plan_dir = REPAIR / historical / 'development' / ds / 'R2' / 'plan'
            else:
                plan_dir = root / arm / 'plan'
            preps = []
            for path in sorted((workspace / plan_dir).glob('*.json')):
                item = read(path.relative_to(workspace))
                prep = item['preparation']
                sample = next(s for s in samples if s['id'] == prep['id'])
                if variant == 'R2':
                    require(item['sample_hash'] == digest(sample), 'R2 sample binding changed')
                else:
                    protocol = p3 if variant == 'R3' else p4
                    require(item['binding'] == digest([protocol, sample, 'plan']), 'Candidate sample binding changed')
                preps.append(prep)
            plan_index = exact_index(preps, ds, ids)
            scores = {}
            if ds == 'wikitq':
                official = read(root / arm / 'official/scores.json')
                require(official['predictions_structured_sha256'] == digest(sorted(preds, key=lambda p: (p['dataset'], p['id']))),
                        'Official score/prediction binding changed')
                require(len(official['scores']) == 100, 'Official scores incomplete')
                scores = {r['id']: r['score'] for r in official['scores']}
                require(set(scores) == set(ids), 'Official score coverage differs')
            rows = []
            for s in samples:
                pred = pi[s['id']]
                score = (scores[s['id']] if ds == 'wikitq' else
                         int(pred['status'] == 'ok' and type(pred['answer']) is int and pred['answer'] == s['reference'])
                         if ds == 'tabfact' else None)
                r = observation(s, plan_index[s['id']], pred, score)
                r['variant'] = variant
                prep = plan_index[s['id']]
                if prep['status'] == 'prepared':
                    # 当前执行器重放只作兼容性证据，不替换旧运行记录或产生新分数。
                    state, trace = run_plan(TableState.from_table(s['table']), prep['operations'])
                    require(trace == prep['trace'], 'Current executor differs from recorded execution trace')
                    require(sorted(state.evidence) == prep['evidence'], 'Final source evidence differs')
                    replay_counts[f'{ds}/{variant}'] += 1
                    r['current_cpu_replay_matches_historical_trace'] = True
                else:
                    # 失败候选不能用已回滚的空operations列表冒充重放通过。
                    r['current_cpu_replay_matches_historical_trace'] = None
                rows.append(r)
            groups[f'{ds}/{variant}'] = summarize(rows)
            archived_metric = report4['R4'] if variant == 'R4' else report3['baseline' if variant == 'R2' else 'R3']
            groups[f'{ds}/{variant}']['archived_metric'] = archived_metric
            if ds != 'fetaqa':
                require(sum(r['official_score'] for r in rows) / 100 == archived_metric['accuracy'],
                        'Recount differs from archived primary metric')
            all_rows.extend(rows)
    output.mkdir(parents=True, exist_ok=True)
    def save(name, value):
        (output / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    # 输入集合固定完成后再写产物，绝不把新产物读回当新样本。
    save('input-files.json', inputs)
    save('summary.json', {'scope': 'original development only; R2 primary, R3/R4 historical comparisons',
                         'new_model_inference': False, 'confirmation_read': False, 'test_read': False,
                         'historical_scores_changed': False, 'groups': groups,
                         'current_cpu_prepared_trace_replays': dict(replay_counts),
                         'replay_scope': 'prepared operations only; not a replay of model/tokenizer or failed candidates',
                         'script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                         'input_manifest_hash': digest(inputs)})
    (output / 'cases.jsonl').write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in all_rows), encoding='utf-8')
    print(json.dumps(groups, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, default=Path('.'))
    parser.add_argument('--output', type=Path, default=Path('runs/development-offline-diagnosis-20261119'))
    args = parser.parse_args()
    audit(args.workspace.resolve(), args.output.resolve())
