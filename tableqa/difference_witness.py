"""Narrow, auditable differences over a pair of independently identified rows.

The table and the statement are the only inputs to the training-side probe.
For an existing trace, a second gate requires the original teacher's projected
operands and the replayed comparison branches to agree with that probe.
"""
import re
from decimal import Decimal, localcontext

from .comparison_branches import comparison_view
from .core import ExecutionError, TableState, run_plan
from .data import digest

_COUNTS = {
    "point": "points", "goal": "goals", "vote": "votes", "seat": "seats",
    "run": "runs", "hit": "hits", "win": "wins", "loss": "losses",
    "match": "matches", "game": "games", "medal": "medals", "try": "tries",
    "touchdown": "touchdowns", "rebound": "rebounds", "assist": "assists",
    "reception": "receptions", "yard": "yards", "home run": "home runs",
    "point against": "points against", "point for": "points for",
    "goal against": "goals against", "goal for": "goals for",
}
_NAMES = {name: plural for name, plural in _COUNTS.items() for name in (name, plural)}
_CLOCK = re.compile(r"([0-9]{1,5}):([0-5][0-9]\.[0-9]{1,6})")
_COUNT = re.compile(r"0|[1-9][0-9]{0,11}|[1-9][0-9]{0,2}(?:,[0-9]{3}){1,3}")
_DIRECTED = re.compile(
    r"(.+?) (have|has|had|score|scored) ([0-9,.]{1,19}) (more|less|fewer) "
    r"([a-z ]{1,32}) than (.+)"
)
_ABSOLUTE = re.compile(
    r"(?:the )?difference in (?:time of the )?([a-z ]{1,24}?) (?:for|between|of) "
    r"(.+?) and (.+?) (?:be|is|was) ([0-9,.]{1,19})( seconds?)?"
)


def _norm(text):
    return " ".join(text.casefold().split()) if isinstance(text, str) else ""


def _number(text, measure):
    if _COUNT.fullmatch(text):
        return Decimal(text.replace(",", ""))
    if measure == "points" and re.fullmatch(r"(?:0|[1-9][0-9]{0,11})\.[0-9]{1,6}", text):
        return Decimal(text)
    return None


def claim(question):
    """Recognize only a complete two-operand assertion, keeping statement order."""
    text = _norm(question).removesuffix(".").rstrip()
    if not text or len(text) > 512:
        return None
    direct = _DIRECTED.fullmatch(text)
    absolute = _ABSOLUTE.fullmatch(text)
    if direct:
        left, verb, target, relation, metric, right = direct.groups()
        if metric.endswith(" against them"):
            metric = metric.removesuffix(" them")
        measure = _NAMES.get(metric)
        if verb in ("score", "scored") and measure not in {"points", "goals", "runs", "touchdowns"}:
            return None
        mode = "left_minus_right" if relation == "more" else "right_minus_left"
        amount = _number(target, measure)
        if amount == 0:
            return None
    elif absolute:
        metric, left, right, target, unit = absolute.groups()
        mode = "absolute"
        if metric in ("time", "best time"):
            # Bare integer clock differences have no unambiguous unit.
            if not re.fullmatch(r"(?:0|[1-9][0-9]{0,6})(?:\.[0-9]{1,6})?", target):
                return None
            if not unit and "." not in target:
                return None
            measure, amount = metric, Decimal(target)
        else:
            if unit or "time of the " in text:
                return None
            measure = _NAMES.get(metric)
            amount = _number(target, measure)
    else:
        return None
    if not measure or amount is None or left == right:
        return None
    for key in (left, right):
        if len(key) > 120 or not any(c.isalpha() for c in key):
            return None
        if re.search(r"\b(?:and|than|except|not|never|neither|either|only|both|or)\b", key):
            return None
    return dict(entities=[left, right], measure=measure, target=str(amount), mode=mode,
                unit="seconds" if measure in {"time", "best time"} else measure)


def _binding(table, parsed):
    """Require unique headers and exact row keys before accepting any projection."""
    headers = [_norm(h) for h in table["headers"]]
    rows = table["rows"]
    if not rows or any(len(row) != len(headers) for row in rows):
        return None
    measure = parsed["measure"]
    if measure in ("points", "goals") and any(
            _NAMES.get(h) in (measure + " for", measure + " against") for h in headers):
        return None
    fields = [j for j, h in enumerate(headers)
              if _NAMES.get(h, h) == measure or (measure == "best time" and h == "best")]
    if len(fields) != 1:
        return None
    j = fields[0]
    keys = []
    for k in range(len(headers)):
        if k == j:
            continue
        locations = [[i for i, row in enumerate(rows) if _norm(row[k]) == key]
                     for key in parsed["entities"]]
        if all(len(x) == 1 for x in locations):
            keys.append((k, [x[0] for x in locations]))
        elif all(locations):
            return None
    if len(keys) != 1:
        return None
    if parsed["unit"] == "seconds" and not all(_CLOCK.fullmatch(_norm(row[j])) for row in rows):
        return None
    return j, *keys[0]


def difference_witness(question, table, operations=None):
    """Return a separate assertion receipt or abstain. Never rewrite an old trace."""
    parsed = claim(question)
    if parsed is None:
        return None
    binding = _binding(table, parsed)
    if binding is None:
        return None
    j, k, indices = binding
    measure, key = f"c{j}", f"c{k}"
    selected = [f"r{i}" for i in indices]
    if operations is not None:
        view = comparison_view(question, table, operations)
        if (not view or view["key"] != key
                or any(op["op"] != "select" or op.get("mode") != "first" for op in view["omitted"])):
            return None
        if (any(op["op"] == "group_aggregate" for op in view["operations"])
                or any(len(branch["row_ids"]) != 1 for branch in view["branches"])
                or {row["row_id"] for row in view["rows"]} != set(selected)
                or any(measure not in {f["column"] for f in r["fields"]} for r in view["rows"])):
            return None
        plan = view["operations"]
    else:
        plan = [dict(op="filter", column=key, type="text", cmp="in",
                     value=[table["rows"][i][k] for i in indices]),
                dict(op="project", columns=[key, measure]), dict(op="abstract")]
    try:
        final, _ = run_plan(TableState.from_table(table), plan)
    except ExecutionError:
        return None
    if final.row_ids != [f"r{i}" for i in sorted(indices)]:
        return None
    operands = []
    with localcontext() as ctx:
        ctx.prec = 32
        for rid in selected:
            if any(set(final.lineage[rid][c]) != {f"{rid}:{c}"} for c in (key, measure)):
                return None
            row = final.rows[final.row_ids.index(rid)]
            raw = _norm(row[measure])
            if parsed["unit"] == "seconds":
                time = _CLOCK.fullmatch(raw)
                if not time:
                    return None
                value = Decimal(time[1]) * 60 + Decimal(time[2])
            else:
                value = _number(raw, parsed["measure"])
                if value is None:
                    return None
            operands.append(dict(key_cell=f"{rid}:{key}", cell=f"{rid}:{measure}",
                                 entity=row[key], raw=row[measure], value=str(value)))
        delta = Decimal(operands[0]["value"]) - Decimal(operands[1]["value"])
        observed = {"absolute": abs(delta), "left_minus_right": delta,
                    "right_minus_left": -delta}[parsed["mode"]]
        return dict(claim=parsed, operations=plan, operands=operands, observed=str(observed),
                    answer=int(observed == Decimal(parsed["target"])),
                    source=digest([question, table, operations]), teacher_bound=operations is not None)
