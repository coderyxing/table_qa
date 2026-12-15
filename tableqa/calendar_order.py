"""Opt-in Gregorian ordering for complete dates with an English month name."""
from copy import deepcopy
from datetime import date
from decimal import Decimal
import re

from .core import ExecutionError
from .numeric_views import _execute_with_parser

MONTHS = "january february march april may june july august september october november december".split()
SPEC = {"kind": "named_month_date"}


def ordinal(cell, spec):
    if spec != SPEC or not isinstance(cell, str) or len(cell) > 64:
        raise ExecutionError("Expected a complete named-month date")
    text = cell.strip().lower()
    match = re.fullmatch(r"([0-9]{1,2})\s+([a-z]+)\s+([0-9]{4})", text)
    if match:
        day, month, year = match.groups()
    else:
        match = re.fullmatch(r"([a-z]+)\s+([0-9]{1,2})\s*,\s*([0-9]{4})", text)
        if not match:
            raise ExecutionError("Missing or ambiguous date fields")
        month, day, year = match.groups()
    try:
        value = date(int(year), MONTHS.index(month)+1, int(day))
    except ValueError as exc:
        raise ExecutionError("Invalid calendar date") from exc
    start = len(cell) - len(cell.lstrip())
    return Decimal(value.toordinal()), dict(start=start, end=start+len(cell.strip()),
        value=cell.strip(), coordinate_system="Python Unicode codepoints; end exclusive",
        copy_verified=True, numeric_value=str(value.toordinal()), iso=value.isoformat())


def execute_date(state, operation):
    """Only replace ordered text comparisons. Preserve source values and scope."""
    op = deepcopy(operation)
    if op.get("type") != "text" or not (op.get("op") == "sort" or
            (op.get("op") == "filter" and op.get("cmp") in {"gt","lt","ge","le"})):
        raise ExecutionError("Expected a text ordering operation")
    allowed = {"op","type","column"} | ({"descending"} if op["op"]=="sort" else {"cmp","value"})
    if set(op) - allowed:
        raise ExecutionError("Unsupported ordering options")
    op.update(type="number", numeric_view=SPEC)
    if op["op"] == "filter":
        op["value"] = str(ordinal(op.get("value"), SPEC)[0])
    return _execute_with_parser(state, operation, op, ordinal, "calendar-order-v1", True)
