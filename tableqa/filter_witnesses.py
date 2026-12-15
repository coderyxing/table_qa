"""Diagnostic witnesses for an empty conjunction, without changing the executed chain."""
from .core import TableState, run_plan, ExecutionError


def filter_witnesses(table, operations):
    """Recheck each filter on the source table. Union rows are NOT conjunction matches."""
    if not operations or operations[-1] != {"op": "abstract"}:
        return None
    filters = operations[:-1]
    if len(filters) < 2 or any(op.get("op") != "filter" for op in filters):
        return None
    source = TableState.from_table(table)
    try:
        final, trace = run_plan(source, operations, dependency=False)
        if final.view()["row_ids"]:
            return None
        branches = []
        for op in filters:
            state, _ = run_plan(source, [op], dependency=False)
            branches.append(state.view()["row_ids"])
    except ExecutionError:
        return None
    if set.intersection(*(set(ids) for ids in branches)):
        raise ValueError("Independent matches contradict empty conjunction")
    first_empty = next(i for i, step in enumerate(trace) if not step["after"]["row_ids"])
    union = set().union(*branches)
    rows = [{"row_id": f"r{i}", "values": values}
            for i, values in enumerate(table["rows"]) if f"r{i}" in union]
    return dict(empty_result=True, first_empty_step=first_empty+1,
                previous_rows=trace[first_empty]["before"]["row_ids"],
                headers=table["headers"], source_count=len(table["rows"]),
                independent_matches=[dict(predicate=op, row_ids=ids)
                                     for op, ids in zip(filters, branches, strict=True)],
                diagnostic_rows=rows)


def comparison_candidate(question, table, operations):
    """Propose evidence for two explicit operands. No label or answer is inferred."""
    import re
    witness = filter_witnesses(table, operations)
    if not witness:
        return None
    text = " ".join(question.casefold().split())
    if re.search(r"\b(?:same row|same record|same person|same game|all other|any other|overall)\b", text):
        return None
    by_column = {}
    for match in witness["independent_matches"]:
        op = match["predicate"]
        if op["cmp"] != "eq" or not match["row_ids"] or op.get("numeric_view"):
            return None
        if op.get("type") == "text" and isinstance(op["value"], str):
            by_column.setdefault(op["column"], {})[op["value"]] = match["row_ids"]
    pairs = [(c, values) for c, values in by_column.items() if len(values) > 1]
    if len(pairs) != 1 or len(pairs[0][1]) != 2:
        return None
    col, values = pairs[0]
    positions = []
    for value in values:
        literal = " ".join(value.casefold().split())
        if not literal:
            return None
        hits = list(re.finditer(r"(?<!\w)" + re.escape(literal) + r"(?!\w)", text))
        if len(hits) != 1:
            return None
        positions.append(hits[0].span())
    (start, end), (other, _) = sorted(positions)
    if end >= other:
        return None
    between = text[end:other]
    if not (re.search(r"\b(?:while|whereas|than|same as|same year|compared with|compared to)\b", between)
            or (re.search(r"\bdifference\b", text[:start]) and re.search(r"\band\b", between))):
        return None
    a, b = values.values()
    if set(a) & set(b):
        return None
    proposal = [dict(op="filter", column=col, cmp="in", value=list(values), type="text"),
                dict(op="abstract")]
    result, _ = run_plan(TableState.from_table(table), proposal, dependency=False)
    ids = result.view()["row_ids"]
    if set(ids) != set(a) | set(b) or len(ids) != len(set(ids)):
        raise ValueError("Operand scope changed")
    return dict(original_empty=True, operations=proposal, operand_rows=values, row_ids=ids,
                pending=[op for op in operations[:-1] if op["column"] != col or op["type"] != "text"])
