"""Separate source witnesses for mutually exclusive FeTaQA equality filters."""
from tableqa.core import TableState, run_plan


def parallel_rows(table, operations):
    """Keep the original empty result. Return only separately witnessed alternatives."""
    if not operations or operations[-1]["op"] != "abstract" or any(
        op["op"] not in ("project", "filter") for op in operations[:-1]
    ):
        return None
    initial = TableState.from_table(table)
    final, _ = run_plan(initial, operations)
    if final.rows:
        return None
    groups = {}
    for i, op in enumerate(operations):
        if op["op"] == "filter" and op["cmp"] == "eq" and "numeric_view" not in op:
            groups.setdefault(op["column"], []).append(i)
    conflicts = [indices for indices in groups.values() if len(indices) > 1]
    if len(conflicts) != 1:
        return None
    indices = conflicts[0]
    branches, used = [], set()
    for keep in indices:
        branch = [op for i, op in enumerate(operations) if i not in indices or i == keep]
        state, _ = run_plan(initial, branch)
        if not state.rows or used.intersection(state.row_ids):
            return None
        used.update(state.row_ids)
        branches.append(dict(step=keep, row_ids=state.row_ids))
    return dict(branches=branches, rows=[r for r in initial.row_ids if r in used])
