"""Retrospective WikiTQ duration replay. Never turn a cell match into an official score."""
import json
from pathlib import Path
import re

from scripts.run_failure_readout import load_cases
from tableqa.core import TableState, execute, ExecutionError
from tableqa.duration_order import execute_duration
from tableqa.operation_language import FOUR_TYPES, lower_operation


def replay(sample, plan):
    if plan["id"] != sample["id"] or sample["dataset"] != "wikitq":
        raise ValueError("Unexpected input")
    first = plan["generation_trace"][0]
    if not str(first["error"]).startswith("Ambiguous numeric value:"):
        return
    q = sample["question"].casefold()
    if not re.search(r"\b(track|song)\b", q) or not re.search(r"\b(longest|shortest)\b", q):
        return
    ops = json.loads(first["response"]["text"])["operations"]
    if [o["op"] for o in ops] != ["Delete_unrelated_column", "Groupby_or_sortby_column",
                                  "Select_key_rows", "Generate_key_rows_abstract"]:
        return
    _, sort, extreme, _ = ops
    col = extreme.get("column")
    if (sort.get("column") != col or sort.get("mode") != "sortby" or extreme.get("mode") != "extreme"
            or not re.fullmatch(r"c[0-9]+", col or "")):
        return
    headers = sample["table"]["headers"]
    if int(col[1:]) >= len(headers) or headers[int(col[1:])].casefold() not in {"length", "duration"}:
        return
    state = TableState.from_table(sample["table"])
    spec = dict(kind="minutes_seconds")
    try:
        state = execute(state, lower_operation(ops[0], FOUR_TYPES), True)
        state, order = execute_duration(state, dict(sort, type="number", numeric_view=spec))
        state, selection = execute_duration(state, dict(extreme, numeric_view=spec))
        state = execute(state, lower_operation(ops[-1], FOUR_TYPES), True)
    except ExecutionError:
        return
    if len(selection["extractions"]) != len(sample["table"]["rows"]):
        raise ValueError("Incomplete comparison population")
    return dict(id=sample["id"], table=sample["table_id"], row_ids=state.row_ids,
                cells=[r[col] for r in state.rows], compared=len(order["extractions"]))


if __name__ == "__main__":
    root = Path("runs/literature-development-20261210/transfer-retained")
    for sample, plan, _ in load_cases(root, "wikitq"):
        result = replay(sample, plan)
        if result:
            print(json.dumps(result))
