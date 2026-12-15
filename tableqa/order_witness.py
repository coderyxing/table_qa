"""Order witnesses for WikiTQ. Read a complete source axis before filtering it.

An optional prior plan supplies the binding of each anchor to a column. Replacing
an invalid order of operations is recorded as a new proposal, never as successful
execution of the prior plan. No answer labels or predicted answers are inputs.
"""
import re
from itertools import groupby

from .core import ExecutionError, TableState, run_plan
from .count_binding import _norm, _safe, simple_table
from .operation_language import FOUR_TYPES_ROW_IDS, decode_operations, encode_operations


def runs(mask):
    """Maximal contiguous blocks of true positions in displayed order."""
    return [[i for i, _ in group] for active, group in groupby(enumerate(mask), key=lambda x: x[1])
            if active]


def streak_bounds(mask):
    """Unknown records may or may not extend a streak. Return sharp bounds."""
    if any(v is not True and v is not False and v is not None for v in mask):
        raise ValueError("Expected ternary membership")
    def longest(active):
        return max(map(len, runs(active)), default=0)
    return longest(v is True for v in mask), longest(v is not False for v in mask)


def _label(value):
    return _norm(value).strip('"“”').strip()


def _ordered(headers, rows, names, ties=False):
    columns = [i for i, h in enumerate(headers) if h in names]
    if len(columns) != 1:
        return None
    j = columns[0]
    nums = [_norm(row[j]) for row in rows]
    if not all(re.fullmatch(r"[0-9]{1,9}", v) for v in nums):
        return None
    values = list(map(int, nums))
    if len(set(values)) < 2 or (not ties and len(set(values)) < len(values)):
        return None
    if values != sorted(values):
        return None
    return f"c{j}"


def _neighbors(text, headers, rows):
    # 'Listed' means table order. Other bare before/after relations are ambiguous.
    for c, h in enumerate(headers):
        if headers.count(h) != 1 or not re.fullmatch(r"[a-z][a-z -]*", h):
            continue
        head = r"(?:who|what|which) (?:(?:is|was) )?(?:the )?"
        named = re.escape(h) + r" (?:(?:is|was) )?"
        explicit = re.fullmatch(head + r"(?:(next|previous) )?" + named
                                + r"(?:(listed) )?(?:(right|directly|immediately) )?"
                                  r"(above|below|before|after) (.+)", text)
        if explicit:
            cue, listed, adjacent, direction, anchor = explicit.groups()
            delta = 1 if direction in ("below", "after") else -1
            if cue and delta != (1 if cue == "next" else -1):
                continue
            if not (listed or adjacent or cue) and direction in ("before", "after"):
                continue
            order = "display"
        else:
            # Event order must be established by an actual sequence column.
            event = re.fullmatch(head + named + r"that (?:the )?team (?:drafted|selected|picked)"
                                r" (after|before) (.+)", text)
            if not event:
                continue
            direction, anchor = event.groups()
            order = _ordered(headers, rows, {"pick", "overall pick", "selection"})
            if not order:
                continue
            delta = 1 if direction == "after" else -1
        values = [r[c] for r in rows]
        name = _label(anchor)
        if not _safe(values) or not _safe([name]) or not re.search(r"[^\W\d_]", name):
            continue
        blocks = runs(_label(v) == name for v in values)
        if len(blocks) != 1 or (len(blocks[0]) > 1 and direction not in ("above", "below")):
            continue
        block = blocks[0]
        target = (block[0] if delta < 0 else block[-1]) + delta
        if 0 <= target < len(rows):
            yield dict(kind="neighbor", column=c, anchors=block, selected=[target],
                       order=order, offset=delta)


def _interval(text, headers, rows):
    match = re.fullmatch(r"how many (?:draft )?(picks|records|rows|entries|players|teams|events|games)"
                         r" (?:(?:are|were) (?:there )?)?between (.+?) and (.+)", text)
    if not match:
        return
    unit, left, right = match.groups()
    left, right = _label(left), _label(right)
    if left == right or not _safe([left, right]) or not all(re.search(r"[^\W\d_]", v) for v in (left, right)):
        return
    if unit in ("picks", "games", "events"):
        order = _ordered(headers, rows, {unit[:-1], unit[:-1] + " no", unit[:-1] + " number"})
        if order is None:
            return
    else:
        order = "display"
    for c, h in enumerate(headers):
        if not h or headers.count(h) != 1 or (unit in ("players", "teams") and h != unit[:-1]):
            continue
        values = [r[c] for r in rows]
        names = [_label(v) for v in values]
        if not _safe(values) or names.count(left) != 1 or names.count(right) != 1:
            continue
        start, end = sorted([names.index(left), names.index(right)])
        if unit in ("players", "teams") and len(set(names)) != len(names):
            continue
        yield dict(kind="interval", column=c, anchors=[start, end],
                   selected=list(range(start + 1, end)), order=order)


def _winning_streak(text, headers, rows):
    # The estimand is the longest sequence of listed results, not a year gap.
    personal = re.fullmatch(r"how many consecutive wins did (.+) have", text)
    unnamed = re.fullmatch(r"what (?:is|was) (?:his|her|their|the) (?:highest|largest|maximum) "
                           r"number of consecutive wins", text)
    if not personal and not unnamed:
        return
    order = _ordered(headers, rows, {"year"}, ties=True)
    if not order:
        return
    for c, h in enumerate(headers):
        if headers.count(h) != 1:
            continue
        if personal and h == "winner":
            target = _label(personal[1])
        elif unnamed and h in ("outcome", "result"):
            candidates = {_label(r[c]) for r in rows} & {"w", "win", "won", "winner"}
            if len(candidates) != 1:
                continue
            target = candidates.pop()
        else:
            continue
        if not _safe([target]) or not re.search(r"[^\W\d_]", target):
            continue
        mask = [_label(r[c]) == target if _safe([r[c]]) else None for r in rows]
        lower, upper = streak_bounds(mask)
        blocks = runs(v is True for v in mask)
        if (lower != upper or lower < 2
                or (personal and sum(len(g) > 1 for g in blocks) != 1)):
            continue
        yield dict(kind="win_streak", column=c, anchors=[i for g in blocks for i in g],
                   selected=next(g for g in blocks if len(g) == lower), order=order,
                   unknown=[i for i, v in enumerate(mask) if v is None],
                   bounds=[lower, upper], blocks=blocks)


def _aligned(ops, proposal, rows):
    """Only repair an isolated anchor selection, never drop extra filters."""
    c = proposal["column"]
    values = {_label(rows[i][c]) for i in proposal["anchors"]}
    predicates = [op for op in ops if op.get("op") == "filter"]
    if not ops or ops[-1] != {"op": "abstract"} or len(predicates) != len(values):
        return False
    # A prior restriction might define a different reference population.
    # Never expand such a selection back to the full table.
    end = max(i for i, op in enumerate(ops) if op["op"] == "filter")
    if any(op["op"] not in {"project", "filter"} for op in ops[:end]):
        return False
    if any(op.get("op") not in {"filter", "select", "group_aggregate", "sort", "project"}
           or "assert" in op for op in ops[:-1]):
        return False
    if any(op.get("column") != f"c{c}" or op.get("cmp") != "eq" or op.get("type") != "text"
           for op in predicates):
        return False
    if any(op["op"] == "sort" and (op.get("column") != proposal["order"] or op.get("descending"))
           for op in ops):
        return False
    return {_label(op.get("value")) for op in predicates} == values


def order_witness(question, table, prior_operations=None):
    """Bind from the public table, optionally require the teacher's exact predicates."""
    headers = [_norm(h) for h in table["headers"]]
    rows = table["rows"]
    text = _norm(question).rstrip("?. ")
    if not simple_table(headers, rows) or len(rows) < 2:
        return None
    proposals = [v for fn in (_neighbors, _interval, _winning_streak) for v in fn(text, headers, rows)]
    if len(proposals) != 1:
        return None
    proof = proposals[0]
    if prior_operations is not None and not _aligned(prior_operations, proof, rows):
        return None
    ids = [f"r{i}" for i in proof["selected"]]
    col = f"c{proof['column']}"
    ops = [{"op": "select", "mode": "rows", "row_ids": ids}, {"op": "project", "columns": [col]}]
    count = proof["kind"] != "neighbor"
    if count:
        ops.append({"op": "group_aggregate", "by": [], "aggregations": [{"fn": "count", "as": "total"}]})
    ops.append({"op": "abstract"})
    public = encode_operations(ops, FOUR_TYPES_ROW_IDS)
    decoded = decode_operations(public, FOUR_TYPES_ROW_IDS)
    if ops != decoded:
        raise ValueError("Row-selection round trip mismatch")
    try:
        state, trace = run_plan(TableState.from_table(table), decoded)
    except ExecutionError:
        return None
    if trace[0]["before"]["row_ids"] != [f"r{i}" for i in range(len(rows))] or trace[0]["after"]["row_ids"] != ids:
        raise ValueError("Source domain or selection changed")
    if count:
        if state.rows != [{"total": len(ids)}]:
            raise ValueError("Count does not agree with selected rows")
        value = state.rows[0]["total"]
    else:
        if state.row_ids != ids or state.lineage[ids[0]][col] != {ids[0] + ":" + col}:
            raise ValueError("Answer lost cell provenance")
        value = state.rows[0][col]
    return dict(kind=proof["kind"], value=str(value), protocol=FOUR_TYPES_ROW_IDS,
                operations=public, witness=dict(proof, domain_size=len(rows)),
                teacher_bound=prior_operations is not None)
