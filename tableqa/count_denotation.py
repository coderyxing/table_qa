"""Optional count readout for explicit WikiTQ count queries over executed plans."""
import re
from .core import ExecutionError, TableState, compare, number, run_plan


_QUERY = re.compile(
    r"^(?:how many|(?:(?:what (?:is|are|was|were)|give(?: me)?|tell me) )?(?:the )?(?:total )?number of) (.+)$")
_EXCLUDE = re.compile(
    r"\b(?:average|mean|difference|consecutive|between|respectively|except|not|"
    r"highest|lowest|most frequent|percentage|ratio|other than|per|each)\b")
_NAMES = "zero one two three four five six seven eight nine ten".split()
_BOUNDS = {"at least": "ge", "at most": "le", "more than": "gt", "less than": "lt",
           "fewer than": "lt", "over": "gt", "under": "lt"}


def _plural_matches(noun, header):
    word = header.strip().casefold()
    if not re.fullmatch("[a-z]+", word):
        return False
    if re.search(r"[^aeiou]y$", word):
        plural = word[:-1] + "ies"
    elif word.endswith(("s", "x", "z", "ch", "sh")):
        plural = word + "es"
    else:
        plural = word + "s"
    return noun in {word, plural}


def _bound(text):
    words = "|".join(_NAMES)
    quantity = rf"(?:[0-9]+(?:,[0-9]{{3}})*|{words})"
    match = re.search(r"\b(" + "|".join(_BOUNDS) + r") (" + quantity + r")(?![\w.,%])", text)
    if match:
        cmp, raw = _BOUNDS[match[1]], match[2]
    else:
        match = re.search(r"(?<![\w.,+\-])(" + quantity + r") or (more|less|fewer)\b", text)
        if not match:
            return None
        cmp, raw = ("ge" if match[2] == "more" else "le"), match[1]
    return cmp, _NAMES.index(raw) if raw in _NAMES else number(raw)


def _filter_matches(text, op):
    cmp, value = op["cmp"], op.get("value")
    if "numeric_view" in op:
        return False
    if cmp in ("ge", "le", "gt", "lt"):
        return _bound(text) == (cmp, number(value))
    if cmp not in ("eq", "contains") or _bound(text) is not None:
        return False
    literal = " ".join(str(value).casefold().split())
    return bool(literal and re.search(r"(?<!\w)" + re.escape(literal) + r"(?!\w)", text))


def _read(question, table, ops):
    text = " ".join(question.casefold().split()).rstrip("?.")
    match = _QUERY.fullmatch(text)
    if (not match or _EXCLUDE.search(text) or not ops or ops[-1] != {"op": "abstract"}
            or text.count("how many") + text.count("number of") != 1):
        return None
    subject = match[1]
    if re.match(r"(?:more|less|fewer|of|days?|years?|hours?|points?|minutes?)\b", subject):
        return None
    positions = [i for i, op in enumerate(ops) if op["op"] == "group_aggregate"]
    if len(positions) != 1:
        return None
    i = positions[0]
    group = ops[i]
    aggregations, keys = group["aggregations"], group["by"]
    if len(aggregations) != 1 or aggregations[0]["fn"] != "count" or len(keys) > 1:
        return None
    count = aggregations[0]["as"]
    front, tail = ops[:i], ops[i + 1:-1]
    if any(a["op"] not in ("project", "filter") for a in front):
        return None
    filters = [a for a in front if a["op"] == "filter"]
    if len(filters) + len(tail) > 1:
        return None
    source = TableState.from_table(table)
    delivered, _ = run_plan(source, ops)
    domain, _ = run_plan(source, front)
    if not domain.rows or not delivered.rows:
        return None
    if any(str(r[0]).strip().casefold() in {"total", "grand total", "subtotal"} for r in table["rows"]):
        return None
    groups, _ = run_plan(domain, [group])
    seen, members = set(), {}
    for gid, record in zip(groups.row_ids, groups.rows, strict=True):
        rows = {c.split(":")[0] for c in groups.lineage[gid][count]}
        if rows & seen or not rows or len(rows) != record[count]:
            raise ValueError("Aggregate count and contributing rows disagree")
        members[gid] = [r for r in domain.row_ids if r in rows]
        seen.update(rows)
    if seen != set(domain.row_ids):
        raise ValueError("Incomplete count partition")
    distinct = re.match(r"^(?:distinct|different|unique) ", subject)
    if not keys:
        if (tail or len(filters) != 1 or distinct or not _filter_matches(text, filters[0])
                or re.search(r"\b(?:and|or)\b(?! (?:more|fewer|less)\b)", subject)):
            return None
        f = filters[0]
        if f["cmp"] in ("ge", "le", "gt", "lt"):
            # Even a text-typed plan must agree pointwise with numeric comparison.
            valid = [r for r, row in zip(source.row_ids, source.rows, strict=True)
                     if compare(number(row[f["column"]]), number(f["value"]), f["cmp"])]
            if valid != domain.row_ids:
                return None
        kind, value = "filtered_rows", len(domain.row_ids)
    else:
        if filters or any(not str(row[keys[0]]).strip() for row in groups.rows):
            return None
        head = subject[distinct.end():] if distinct else subject
        if not head:
            return None
        noun = head.split()[0]
        if not _plural_matches(noun, table["headers"][int(keys[0][1:])]):
            return None
        if tail:
            f = tail[0]
            if (f["op"] != "filter" or f["column"] != count or f.get("type") != "number"
                    or f["cmp"] not in ("ge", "le", "gt", "lt") or not _filter_matches(text, f)
                    or re.search(r"\b(?:and|or)\b", head)):
                return None
            kind, value = "qualifying_groups", len(delivered.row_ids)
        else:
            if not re.fullmatch(r"\w+(?: (?:are|were|have been))?(?: (?:listed|covered|recorded|released))?"
                                r"(?: (?:in|on|by) (?:this |the )?(?:table|chart|list))?", head):
                return None
            if not distinct and len(groups.rows) != len(domain.rows) and not re.search(
                    r"\b(?:listed|recorded|released)\b", head):
                return None
            kind, value = ("distinct_keys", len(groups.rows)) if distinct else ("listed_rows", len(domain.rows))
    return dict(kind=kind, value=value, count_field=count, inputs=domain.row_ids,
                members=members, groups=delivered.row_ids, operations=ops)


def count_readout(question, table, operations):
    """Abstain on unsupported operations and ambiguous values. No labels or model answer."""
    try:
        return _read(question, table, operations)
    except ExecutionError:
        return None
