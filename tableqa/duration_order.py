"""Opt-in duration ordering for explicitly declared minute:second columns."""
from decimal import Decimal
import re

from .core import ExecutionError
from .numeric_views import _execute_with_parser
from .operation_language import FOUR_TYPES, lower_operation


def seconds(cell, spec):
    if spec != {"kind": "minutes_seconds"} or not isinstance(cell, str) or len(cell) > 64:
        raise ExecutionError("Expected a declared minutes_seconds cell")
    match = re.fullmatch(r"\s*(([0-9]{1,6}):([0-5][0-9]))\s*", cell)
    if not match:
        raise ExecutionError("Expected whole minutes and two seconds digits in 00..59")
    value = Decimal(60 * int(match[2]) + int(match[3]))
    return value, dict(start=match.start(1), end=match.end(1), value=match[1],
                       coordinate_system="Python Unicode codepoints; end exclusive",
                       copy_verified=True, numeric_value=str(value), unit="seconds")


def execute_duration(state, operation, *, track_evidence=True):
    public = dict(operation)
    spec = public.pop("numeric_view", None)
    if spec != {"kind": "minutes_seconds"}:
        raise ExecutionError("Explicit minutes_seconds format required")
    atomic = lower_operation(public, FOUR_TYPES)
    if not ((atomic["op"] == "sort" and atomic.get("type") == "number") or
            (atomic["op"] == "select" and atomic.get("mode") == "extreme")):
        raise ExecutionError("Duration view only supports numeric ordering or extrema")
    if atomic.get("invalid_number", "error") != "error":
        raise ExecutionError("Duration view requires complete coverage")
    atomic["numeric_view"] = spec
    return _execute_with_parser(state, operation, atomic, seconds, "duration-order-v1", track_evidence)


def track_scope(question, headers):
    """Accept only unqualified album extrema with one unambiguous duration column."""
    text = " ".join(question.casefold().split()).rstrip("?.")
    match = re.fullmatch(
        r"(?:how long (?:is|was)|(?:which|what) (?:is|was)(?: the (?:length|duration) of)?"
        r"|(?:which|what) (?:song|track) (?:is|was)) (?:the )?(longest|shortest)"
        r"(?: (?:song|track))?(?: listed| (?:on|from|in) the album| in terms of time)?", text)
    if not match or not re.search(r"\b(?:song|track)\b", text):
        return None
    labels = [" ".join(h.casefold().split()) for h in headers]
    candidates = [i for i, h in enumerate(labels) if h in {"length", "duration", "time"}]
    if len(candidates) != 1 or labels.count("title") != 1:
        return None
    return dict(column=f"c{candidates[0]}", title=f"c{labels.index('title')}",
                which="max" if match[1] == "longest" else "min",
                field="duration" if text.startswith("how long") or
                re.search(r"\b(?:length|duration) of\b", text) else "title")
