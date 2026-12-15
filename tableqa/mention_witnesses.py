"""Identify lost literal mentions without using reference answers or correctness."""
import re
from collections import defaultdict


def _norm(text):
    return " ".join(re.findall(r"\w+", str(text).casefold()))


def _strings(value):
    if isinstance(value, dict):
        for item in value.values():
            yield from _strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item)
    elif isinstance(value, str):
        yield " " + _norm(value) + " "


def mention_witnesses(question, table, payload, raw_width=None):
    """Only unique source cells. Visibility denotes text presence, not proof."""
    width = len(table["headers"]) if raw_width is None else raw_width
    if not 0 < width <= len(table["headers"]):
        raise ValueError("Invalid source width")
    q = " " + _norm(question) + " "
    cells = defaultdict(list)
    for i, row in enumerate(table["rows"]):
        if len(row) != len(table["headers"]):
            raise ValueError("Ragged table")
        for j, value in enumerate(row[:width]):
            if not isinstance(value, str):
                continue
            term = _norm(value)
            if sum(c.isalpha() for c in term) >= 5 and " "+term+" " in q:
                cells[term].append((i,j))
    visible = list(_strings(payload["evidence"]))
    visible.extend(_strings(payload.get("hierarchical_structure")))
    result = []
    for term, coords in cells.items():
        needle = " "+term+" "
        if len(coords) != 1 or any(needle in " "+other+" " for other in cells if other != term):
            continue
        i,j = coords[0]
        result.append(dict(row_id=f"r{i}", column=f"c{j}", value=table["rows"][i][j],
                           visible=any(needle in segment for segment in visible)))
    return result


def comparison_steps(link, trace):
    """Report source cells present during ordering, without asserting semantic relevance."""
    steps = []
    for i, step in enumerate(trace):
        op = step["operation"]
        if op["op"] not in ("sort", "select", "group_aggregate"):
            continue
        state = step["before"]
        if link["column"] not in state["columns"] or link["row_id"] not in state["row_ids"]:
            continue
        row = state["rows"][state["row_ids"].index(link["row_id"])]
        if row[link["column"]] == link["value"]:
            steps.append(i+1)
    return steps
