"""Exact whole-column frequency queries, using existing four-type operations."""
from collections import defaultdict
import re

from .core import TableState, run_plan
from .operation_language import FOUR_TYPES, encode_operations, decode_operations


def target_column(question, headers):
    text = " ".join(question.casefold().split()).removesuffix("?").strip()
    hits = []
    for j, raw in enumerate(headers):
        label = " ".join(raw.casefold().split())
        if not label:
            continue
        patterns = (
            r"(?:what|which) " + re.escape(label) + r" (?:appears|occurs|is listed|is represented) (?:the )?(?:most|most often|most frequently|most times)",
            r"(?:what|which) " + re.escape(label) + r" is (?:the )?most (?:common|frequent)",
            r"what is (?:the )?most (?:common|frequent) " + re.escape(label),
        )
        if any(re.fullmatch(pattern, text) for pattern in patterns):
            hits.append(j)
    return hits[0] if len(hits) == 1 else None


def frequency_evidence(question, table):
    index = target_column(question, table["headers"])
    if index is None:
        return None
    column = f"c{index}"
    groups = defaultdict(list)
    skipped = []
    for i, row in enumerate(table["rows"]):
        value = row[index]
        if not isinstance(value, str) or value.strip() != value:
            return None
        if value == "":
            skipped.append(f"r{i}")
        else:
            groups[value].append(f"r{i}")
    if not groups or len({v.casefold() for v in groups}) != len(groups):
        return None
    largest = max(map(len, groups.values()))
    winners = [v for v, ids in groups.items() if len(ids) == largest]
    if largest < 2 or any(v.casefold() in {"n/a","na","-","–","—","unknown"} for v in winners):
        return None
    ops = [dict(op="project", columns=[column])]
    if skipped:
        ops.append(dict(op="filter", column=column, cmp="ne", type="text", value=""))
    ops.extend([dict(op="group_aggregate", by=[column], aggregations=[{"fn":"count","as":"total"}]),
                dict(op="select", mode="extreme", column="total", which="max"),
                dict(op="abstract")])
    public = encode_operations(ops, FOUR_TYPES)
    state, _ = run_plan(TableState.from_table(table), decode_operations(public, FOUR_TYPES))
    if [(r[column],r["total"]) for r in state.rows] != [(v,largest) for v in winners]:
        raise ValueError("Group replay mismatch")
    return dict(column=column, operations=public, groups=dict(groups), empty=skipped,
                winners=winners, count=largest)
