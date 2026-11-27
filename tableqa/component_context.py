"""为聚合结果补充同来源原始行；不使用累计扫描证据或参考标注选行。"""
from copy import deepcopy

from .core import ExecutionError


def contributing_rows(sample, state):
    """调用方必须从原表重放获得state；仅返回最终保留结果的根行。

    聚合可能删除年份等描述字段。本视图保留这些根行的全部原列，
    并按最终结果行分别绑定来源；后续筛掉的分组不会重新进入QA。
    """
    table = sample['table']
    allowed = {f'r{i}:c{j}' for i in range(len(table['rows'])) for j in range(len(table['headers']))}
    by_result = {}
    roots = set()
    for rid in state.row_ids:
        cells = set().union(*(state.lineage[rid][c] for c in state.columns))
        if not cells <= allowed:
            raise ExecutionError('Final result lineage references unknown source cells')
        selected = {cell.split(':', 1)[0] for cell in cells}
        by_result[rid] = [f'r{i}' for i in range(len(table['rows'])) if f'r{i}' in selected]
        roots.update(selected)
    return {'role': 'original context of retained computed rows; do not add to computed totals again',
            'scope_correctness': 'not_proven', 'by_result_row': by_result,
            'evidence': {'format': 'table',
                'columns': [{'column': f'c{i}', 'header': h} for i, h in enumerate(table['headers'])],
                'rows': [{'row_id': f'r{i}', 'values': deepcopy(row)}
                         for i, row in enumerate(table['rows']) if f'r{i}' in roots]}}
