"""独立从每步实际行域重算 count；不使用问题或答案判断计划题意。"""
import json


def audit_counts(trace):
    """按实际 by 和输入行数重算全部 count，包括合法空全局组。

    表头位于 columns，不是 rows。这里不按内容猜测或删掉“像表头”的
    数据行；与表头同名的合法数据仍须计数。条件是否漏写另需语义审核。
    """
    checks = []
    for step_index, step in enumerate(trace):
        op = step['operation']
        if op['op'] != 'group_aggregate':
            continue
        counts = [a for a in op['aggregations'] if a['fn']=='count']
        if not counts:
            continue
        rows = step['before']['rows'];by = op.get('by',[])
        groups = {}
        for row in rows:
            key = json.dumps([row[c] for c in by],ensure_ascii=False)
            groups[key] = groups.get(key,0)+1
        if not rows and not by:
            groups['[]'] = 0
        expected = list(groups.values())
        after = step['after']['rows']
        for agg in counts:
            actual = [row[agg['as']] for row in after]
            correct = (len(actual)==len(expected) and
                       all(type(a) in (int,float) and a==b for a,b in zip(actual,expected)))
            checks.append({'step_index':step_index,'output_column':agg['as'],
                           'input_row_count':len(rows),'group_by':by,
                           'expected_counts':expected,'recorded_counts':actual,
                           'matches_actual_data_rows':correct,
                           'question_semantics_verified':False})
    return checks
