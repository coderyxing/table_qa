"""An optional, label-free checker for small fragments of WikiTQ count questions.

The guard derives one explicit operation chain from the question and the table.
It can disagree with a teacher, and makes no training approval decisions.
"""
import re

from .core import ExecutionError, compare, number
from .count_denotation import _plural_matches, count_readout
from .operation_language import FOUR_TYPES, decode_operations, encode_operations

_EMPTY = {"", "-", "–", "—", "?", "na", "n/a", "none", "unknown", "null"}
_COUNT = re.compile(
    r"(?:how many|(?:(?:give(?: me)?|tell me|what (?:is|was)) )?(?:the )?(?:total )?number of)"
    r" (?:total )?(?:(different|distinct|unique) )?([a-z]+)(?: (.*))?")
_LIST = re.compile(
    r"(?:(?:are|were)(?: there)?\b|have been\b)?(?: ?(?:listed|shown|recorded|represented|included|given)\b)?"
    r"(?: ?(?:in|on|by) (?:this |the )?(?:table|chart|list))?")
_AGGREGATE = re.compile(r"^(?:grand total|total|subtotal|overall|average|mean|career)(?:\s|:|$)")
_MEASURES = re.compile(
    r"^(?:years?|months?|days?|hours?|minutes?|seconds?|people|points?|victories|"
    r"wins?|losses|votes?|seats?|goals?|games?|matches|medals?|feet|miles?|met(?:er|re)s?|"
    r"times?|dollars?|more|fewer|less|other|of|per|total|average|consecutive)$")
_ORD = {"more than": "gt", "over": "gt", "at least": "ge", "fewer than": "lt",
        "less than": "lt", "under": "lt", "at most": "le"}
_LIMIT = r"(" + "|".join(_ORD) + r") ([0-9]+(?:,[0-9]{3})*)"


def _norm(x):
    return " ".join(str(x).casefold().split())


def _safe(values):
    return all(x is not None and _norm(x) not in _EMPTY and str(x).strip() == str(x) for x in values)


def simple_table(headers, rows):
    """Block summary rows and malformed grids independently of axis order."""
    return bool(headers and rows and all(
        len(row) == len(headers) and not any(_AGGREGATE.match(_norm(x)) for x in row) for row in rows))


def _numeric(tail, subject, headers, rows):
    # Only a named, unambiguous scalar column. No implicit unit conversions.
    matches = []
    for i, header in enumerate(headers):
        if i == subject or not re.fullmatch("[a-z]+", header):
            continue
        label = re.escape(header)
        pattern = r"(?:with|have|had|having) (?:an? )?" + label + r" (?:of )?" + _LIMIT
        post = r"(?:with|have|had|having) " + _LIMIT + " " + label
        match = re.fullmatch(pattern, tail) or re.fullmatch(post, tail)
        if match:
            matches.append((i, match[1], match[2]))
    if len(matches) != 1:
        return None
    index, phrase, literal = matches[0]
    cells = [row[index] for row in rows]
    if not _safe(cells) or any("%" in str(x) for x in cells):
        return None
    cmp = _ORD[phrase]
    expected = [i for i, cell in enumerate(cells) if compare(number(cell), number(literal), cmp)]
    return dict(op="filter", column=f"c{index}", cmp=cmp, value=literal, type="number"), expected


def _exact(tail, subject, headers, rows):
    explicit = [(j, m[1]) for j, h in enumerate(headers) if h and j != subject
                if (m := re.fullmatch(r"(?:with|whose|where|have|had) (?:an? )?" + re.escape(h)
                                      + r" (?:of|is|was|equals) (.+)", tail))]
    if len(explicit) > 1:
        return None
    if explicit:
        column, literal = explicit[0]
    else:
        part = re.fullmatch(
            r"(?:(?:are|were) )?(?:listed |shown |located |based |originally )?"
            r"(?:in|at|from) (.+)", tail)
        if not part:
            return None
        column, literal = None, part[1]
    if literal.startswith(('"', "'")) and literal.endswith(literal[0]):
        literal = literal[1:-1]
    if (literal in _EMPTY or not re.search("[a-z]", literal)
            or re.search(r"\b(?:and|or|not|except|without|before|after|only|most|least)\b", literal)):
        return None
    hits = set()
    for row in rows:
        for i, value in enumerate(row):
            cell = _norm(value)
            if cell == literal:
                hits.add(i)
            elif re.search(r"(?<!\w)" + re.escape(literal) + r"(?!\w)", cell):
                return None
    if len(hits) != 1 or subject in hits:
        return None
    index = hits.pop()
    cells = [row[index] for row in rows]
    if not _safe(cells) or not headers[index] or headers.count(headers[index]) != 1:
        return None
    if column is None:
        location = r"(?:location|town|state|city|county|province|country|origin|region|city or town|venue)"
        if (not re.fullmatch(location, headers[index])
                or sum(bool(re.fullmatch(location, h)) for j, h in enumerate(headers) if j != subject) != 1):
            return None
    elif column != index:
        return None
    expected = [i for i, cell in enumerate(cells) if _norm(cell) == literal]
    return dict(op="filter", column=f"c{index}", cmp="eq", value=literal, type="text"), expected


def _derive(question, table):
    text = _norm(question).rstrip("?. ").strip()
    parts = _COUNT.fullmatch(text)
    if not parts:
        return None
    distinct, noun, tail = parts.groups()
    headers, rows = [_norm(h) for h in table["headers"]], table["rows"]
    if not simple_table(headers, rows) or not noun.endswith("s") or _MEASURES.fullmatch(noun):
        return None
    matches = [i for i, label in enumerate(headers) if _plural_matches(noun, label)]
    if len(matches) != 1:
        return None
    subject = matches[0]
    names = [row[subject] for row in rows]
    if (not _safe(names) or not all(re.search(r"[^\W\d_]", str(v)) for v in names)
            or any(_norm(v) == headers[subject] for v in names)):
        return None
    normalized = set(map(_norm, names))
    if len(normalized) != len(set(names)) or (not distinct and len(normalized) != len(names)):
        return None
    column = f"c{subject}"
    ops, domain, keys = [], list(range(len(rows))), [column]
    if tail and not _LIST.fullmatch(tail):
        if distinct:
            return None
        test = _numeric(tail, subject, headers, rows) or _exact(tail, subject, headers, rows)
        if not test:
            return None
        filt, domain = test
        if not domain:
            return None
        ops.append(filt)
        keys = []
    ops.extend([dict(op="group_aggregate", by=keys, aggregations=[{"fn": "count", "as": "total"}]),
                dict(op="abstract")])
    public_ops = encode_operations(ops, FOUR_TYPES)
    restored = decode_operations(public_ops, FOUR_TYPES)
    if restored != ops:
        raise ValueError("Lossy plan encoding")
    if keys:
        query = "how many " + ("distinct " if distinct else "") + noun + " are listed"
    else:
        query = "how many " + noun + " " + tail
    result = count_readout(query, table, restored)
    if (not result or result["inputs"] != [f"r{i}" for i in domain]
            or result["value"] != len({_norm(names[i]) for i in domain})):
        return None
    return dict(subject=column, normalized_query=query, operations=public_ops, witness=result)


def derive_count(question, table):
    """Return a checked operation chain and contributing row sets, or abstain."""
    try:
        return _derive(question, table)
    except ExecutionError:
        return None
