"""Construct narrow, replayable WikiTQ condition probes before scoring a candidate.

No question IDs, model predictions, or annotations are available to this module.
The returned value is an audit hypothesis, not a training approval.
"""
import re

from .core import ExecutionError, TableState, number, run_plan
from .count_binding import _norm, _safe, derive_count, simple_table
from .operation_language import FOUR_TYPES, FOUR_TYPES_RELATIVE, encode_operations, decode_operations

_QUESTION = r"(?:which|what|who) (?:(?:is|was) )?(?:the )?"
_NEXT = {"after": 1, "before": -1, "above": -1, "below": 1}
_HIGH = ("highest", "largest", "greatest", "most", "maximum")
_LOW = ("lowest", "smallest", "least", "fewest", "minimum")
_DIRECTION = "(" + "|".join(_HIGH + _LOW) + ")"
_ORDER_RISK = re.compile(r"\b(?:rank|ranking|time|place|position|order|date|seed)\b")
_STOP = re.compile(r"\b(?:and|or|except|either|not|both|other than|between|combined)\b")


def _unquote(literal):
    if len(literal) > 1 and literal[0] in "\"'" and literal[0] == literal[-1]:
        return literal[1:-1].strip()
    return literal


def _single_anchor(rows, literal, column=None):
    # The same anchor spelling in two rows (or two unnamed roles) is ambiguous.
    value = _unquote(literal)
    if not _safe([value]) or _STOP.search(value) or not re.search(r"[^\W\d_]", value):
        return None
    matches = [(i, j) for i, row in enumerate(rows) for j, v in enumerate(row)
               if (column is None or j == column) and _norm(v) == value]
    return matches[0] if len(matches) == 1 else None


def _relative(text, label, col, rows):
    # Accept only an explicit position in list order. A date comparison alone
    # does not authorize taking the next row of a potentially unsorted table.
    match = re.fullmatch(
        _QUESTION + r"(?:(next|previous) )?" + label + r" (?:(?:is|was) )?"
        r"(listed )?(?:(?:immediately|directly|right) )?(after|before|above|below) (.+)", text)
    if not match:
        return
    cue, listed, direction, raw = match.groups()
    offset = _NEXT[direction]
    if cue and offset != (1 if cue == "next" else -1):
        return
    if not cue and not listed and direction in ("before", "after"):
        return
    loc = _single_anchor(rows, raw, col)
    if loc is None or not 0 <= loc[0] + offset < len(rows):
        return
    target = loc[0] + offset
    yield ("neighbor", col, target, dict(op="select", mode="relative", column=f"c{col}",
                                         value=rows[loc[0]][col], offset=offset), [loc[0]])


def _lookup(text, label, col, rows, headers):
    match = re.fullmatch(_QUESTION + r"(?:only )?" + label + r" (?:of|for) (.+)", text)
    if match:
        loc = _single_anchor(rows, match[1])
        if loc is not None and loc[1] != col and headers[loc[1]] and headers.count(headers[loc[1]]) == 1:
            i, j = loc
            yield ("lookup", col, i, dict(op="filter", type="text", column=f"c{j}",
                                          cmp="eq", value=rows[i][j]), [i])
    for j, h in enumerate(headers):
        if j == col or not h or headers.count(h) != 1:
            continue
        relation = re.fullmatch(
            _QUESTION + r"(?:only )?" + label + r" (?:(?:with|has|had) (?:an? |the )?"
            + re.escape(h) + r" (?:of )?|whose " + re.escape(h) + r" (?:is|was) )(.+)", text)
        if relation:
            loc = _single_anchor(rows, relation[1], j)
            if loc:
                i = loc[0]
                yield ("lookup", col, i, dict(op="filter", type="text", column=f"c{j}",
                                              cmp="eq", value=rows[i][j]), [i])


def _extreme(text, label, col, rows, headers):
    for j, h in enumerate(headers):
        if not h or headers.count(h) != 1 or _ORDER_RISK.search(h):
            continue
        if j == col:
            question = _QUESTION + _DIRECTION + r" " + label
        else:
            question = (_QUESTION + label + r" (?:has|had|with) (?:the )?"
                        + _DIRECTION + r" (?:amount of |number of )?" + re.escape(h))
        match = re.fullmatch(question, text)
        if not match:
            continue
        cells = [row[j] for row in rows]
        if not _safe(cells) or len({str(x).endswith("%") for x in cells}) != 1:
            return
        values = [number(x) for x in cells]
        high = match[1] in _HIGH
        selected = (max if high else min)(values)
        if values.count(selected) != 1:
            return
        yield ("extreme", col, values.index(selected),
               dict(op="select", mode="extreme", column=f"c{j}", which="max" if high else "min"), [])


def _cell_probe(text, table):
    rows, headers = table["rows"], [_norm(h) for h in table["headers"]]
    if not simple_table(headers, rows) or len(rows) < 2 or _STOP.search(text):
        return None
    proposals = []
    for col, h in enumerate(headers):
        if not h or headers.count(h) != 1 or not re.search("[a-z]", h):
            continue
        label = re.escape(h)
        proposals.extend(_relative(text, label, col, rows))
        proposals.extend(_lookup(text, label, col, rows, headers))
        proposals.extend(_extreme(text, label, col, rows, headers))
    if len(proposals) != 1:
        return None
    kind, col, pos, atom, anchors = proposals[0]
    if not _safe([rows[pos][col]]) or (kind == "neighbor" and not isinstance(atom["value"], str)):
        return None
    target, rid = f"c{col}", f"r{pos}"
    ops = [atom, {"op": "project", "columns": [target]}, {"op": "abstract"}]
    protocol = FOUR_TYPES_RELATIVE if kind == "neighbor" else FOUR_TYPES
    exported = encode_operations(ops, protocol)
    decoded = decode_operations(exported, protocol)
    if decoded != ops:
        raise ValueError("Lossy cell selection encoding")
    state, _ = run_plan(TableState.from_table(table), decoded)
    answer = rows[pos][col]
    if (state.row_ids != [rid] or state.rows != [{target: answer}]
            or state.lineage[rid][target] != {f"{rid}:{target}"}):
        raise ValueError("Selection or provenance disagrees with the public condition")
    return dict(kind=kind, value=str(answer), protocol=protocol, operations=exported,
                witness=dict(domain_size=len(rows), checked_column=atom["column"],
                             anchors=[f"r{i}" for i in anchors], selected=[rid], field=target))


def probe(question, table):
    text = _norm(question).rstrip("?. ").strip()
    if not text or not table["rows"]:
        return None
    count = derive_count(text, table)
    if count:
        return dict(kind="count", value=str(count["witness"]["value"]), protocol=FOUR_TYPES,
                    operations=count["operations"], witness=count["witness"],
                    subject=count["subject"], normalized_query=count["normalized_query"])
    if not re.match(r"^(?:which|what|who) ", text):
        return None
    try:
        return _cell_probe(text, table)
    except ExecutionError:
        return None
