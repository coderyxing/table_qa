"""An optional readout of both operands of an empty, two-key comparison."""
import re
from datetime import date
from .calendar_order import MONTHS, SPEC, ordinal
from .core import ExecutionError, TableState, run_plan
from .row_abstracts import source_rows


def _spans(text, value, allow_date):
    literal = " ".join(value.casefold().split())
    if not literal:
        return []
    patterns = {re.escape(literal)}
    if allow_date:
        try:
            day = date.fromordinal(int(ordinal(value, SPEC)[0]))
        except ExecutionError:
            pass
        else:
            years = set(re.findall(r"(?<!\w)\d{4}(?!\w)", text))
            if years == {str(day.year)}:
                patterns.add(f"{MONTHS[day.month - 1]} {day.day}")
    return [hit.span() for hit in re.finditer(
        r"(?<!\w)(?:" + "|".join(sorted(patterns, key=len, reverse=True)) + r")(?!\w)", text)]


def _relation(question, values, grouped):
    text = " ".join(question.casefold().split())
    if re.search(r"\b(?:same (?:row|record|game|person)|(?:all|any) other|overall)\b", text):
        return None
    hits = [_spans(text, v, grouped) for v in values]
    if any(len(ranges) != 1 for ranges in hits):
        return None
    (a, b), (c, _) = sorted(h[0] for h in hits)
    if b >= c:
        return None
    between = text[b:c]
    cue = re.search(r"\b(?:than|while|whereas|before|after|ahead of|compared (?:to|with)|same [\w ]{1,32} as)\b",
                    between)
    if not cue and re.search(r"\band\b", between):
        if re.search(r"\bdifference\b", text[:a]):
            cue = re.search(r"\band\b", between)
        elif grouped and re.search(r"\b\d+\b", text[:a]) and re.search(r"\band \d+\b", between):
            cue = re.search(r"\band\b", between)
    if not cue:
        return None
    return dict(normalized_question=text, spans=[list(h[0]) for h in hits], cue=cue.group())


def comparison_view(question, table, operations):
    """Returns alternate evidence and provenance only. Never asserts an answer.

    The prefix can be a projection or a count grouped on the comparison key.
    The branches share the prefix. Only allow sorting and selections if they
    preserve the full membership of each individual operand. The original
    conjunction must have executed and yielded no rows.
    """
    if not operations or operations[-1] != {"op": "abstract"}:
        return None
    eqs = [(i, op) for i, op in enumerate(operations) if op.get("op") == "filter"]
    if len(eqs) != 2:
        return None
    (i, first), (j, second) = eqs
    if any(op.get("cmp") != "eq" or op.get("type") != "text"
           or "numeric_view" in op or not isinstance(op.get("value"), str) for _, op in eqs):
        return None
    key = first["column"]
    if key != second["column"]:
        return None
    prefix = operations[:i]
    groups = [op for op in prefix if op["op"] == "group_aggregate"]
    if len(groups) > 1 or any(op["op"] not in ("project", "group_aggregate") for op in prefix):
        return None
    if groups:
        group = groups[0]
        fns = group["aggregations"]
        if group != prefix[-1] or group["by"] != [key] or len(fns) != 1 or fns[0]["fn"] != "count":
            return None
    values = [first["value"], second["value"]]
    anchor = _relation(question, values, bool(groups))
    if not anchor:
        return None
    parts = (operations[i:j], operations[j:-1])
    if any(op["op"] not in ("sort", "select") for part in parts for op in part[1:]):
        return None
    source = TableState.from_table(table)
    rewritten = [*prefix, dict(first, cmp="in", value=values), {"op": "abstract"}]
    try:
        final, _ = run_plan(source, operations)
        if final.row_ids:
            return None
        shared, _ = run_plan(source, prefix)
        branches = []
        for part in parts:
            selected, _ = run_plan(shared, part[:1])
            end, _ = run_plan(shared, part)
            if not selected.row_ids or set(end.row_ids) != set(selected.row_ids):
                return None
            branches.append(dict(value=part[0]["value"], row_ids=selected.row_ids,
                                 key_cells=sorted({cell for r in selected.row_ids
                                                   for cell in selected.lineage[r][key]})))
        result, _ = run_plan(source, rewritten)
    except ExecutionError:
        return None
    left, right = (set(b["row_ids"]) for b in branches)
    if (left & right or result.row_ids != [r for r in shared.row_ids if r in left | right]
            or len(result.row_ids) != len(left) + len(right)):
        return None
    if set(branches[0]["key_cells"]) & set(branches[1]["key_cells"]):
        return None
    if groups:
        count = groups[0]["aggregations"][0]["as"]
        for branch in branches:
            if len(branch["row_ids"]) != 1:
                return None
            row = result.rows[result.row_ids.index(branch["row_ids"][0])]
            if row[count] != len(branch["key_cells"]):
                return None
    return dict(original_empty=True, anchor=anchor, key=key, branches=branches,
                operations=rewritten, rows=source_rows({"table": table}, result, rewritten),
                omitted=[op for part in parts for op in part[1:]])
