"""离线记录执行过程中哪些条件列在最终证据中消失，不判断题意真值。

条件列消失并不表示计算错误：可信执行器可以正确筛选后只返回计数。
本模块只定位QA无法独立复查条件的结构，不用于硬拦截或训练批准。
输入是已归档且另行重放过的计划，不会调用模型或读取参考答案。
"""
from copy import deepcopy


def inspect_preparation(preparation):
    """为每题保留失败状态；只检查成功轨迹的列域和聚合边界。

    对过滤、排序、极值选择记录真实输入/输出行数及所用列，区分
    原始列与聚合产生的列。只按稳定列ID判断保留情况，不用表头
    字符串匹配，也不把同名聚合列误认为原列仍然存在。
    """
    result = {'status': preparation.get('status'), 'semantic_correctness': 'not_assessed',
              'training_approved': False, 'events': []}
    if preparation.get('status') != 'prepared':
        return result
    trace = preparation.get('trace')
    if not trace or trace[-1]['operation'].get('op') != 'abstract':
        raise ValueError('Prepared evidence must have a completed abstract boundary')
    if [step['operation'] for step in trace] != preparation['operations']:
        raise ValueError('Archived operations and trace differ')
    final_columns = set(trace[-1]['after']['columns'])
    # 聚合可复用列名；跟踪列是否越过了重定义边界，而非只看名称。
    for i, step in enumerate(trace):
        op = step['operation']; kind = op.get('op')
        if kind not in {'filter', 'sort', 'select', 'group_aggregate'}:
            continue
        if kind == 'group_aggregate':
            columns = list(op.get('by', [])) + [a['column'] for a in op['aggregations'] if a.get('column')]
        else:
            columns = [op['column']] if 'column' in op else []
        redefined = set()
        for later in trace[i + 1:]:
            if later['operation'].get('op') == 'group_aggregate':
                redefined.update(a['as'] for a in later['operation']['aggregations'])
        lost = sorted(set(columns) - (final_columns - redefined))
        result['events'].append({
            'step': i, 'operation': deepcopy(op),
            'input_rows': len(step['before']['rows']), 'output_rows': len(step['after']['rows']),
            'read_columns': sorted(set(columns)), 'columns_absent_or_redefined_at_qa': lost,
            'predicate_recheck_data_missing': kind in {'filter', 'select'} and bool(lost),
            'count_rows_aggregation': kind == 'group_aggregate' and any(
                a['fn'] == 'count' and not a.get('column') for a in op['aggregations'])})
    result['empty_final_evidence'] = not trace[-1]['after']['rows']
    result['predicate_recheck_data_missing'] = any(
        e['predicate_recheck_data_missing'] for e in result['events'])
    result['has_count_rows_aggregation'] = any(e['count_rows_aggregation'] for e in result['events'])
    return result
