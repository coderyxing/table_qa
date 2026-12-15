"""Development diagnostic: can the teacher's projection preserve every comparison row?"""
import json
from pathlib import Path

from scripts.audit_numeric_retry_outcomes import DATASETS, load_cases
from scripts.run_fresh_validation import PLAN_FIXTURE, ReplayModel, cfg
from tableqa.numeric_feedback import prepare
from tableqa.projection_dependencies import expand


def projection(sample, plan, details=None):
    first = plan["generation_trace"][0]
    if not plan["metrics"]["repairs"] or not str(first["error"]).startswith("Ambiguous numeric value:"):
        return None
    raw = first["response"]["text"]
    replay = prepare(sample, ReplayModel([raw, PLAN_FIXTURE]), cfg(), distinguish_operands=True)
    start, retry = replay["generation_trace"]
    if start["error"] != first["error"] or start["messages"][1] != first["messages"][1]:
        raise ValueError("Unmatched first call")
    context = json.loads(retry["messages"][1]["content"])["repair_feedback"]
    if context.get("action") not in {"select", "sort"}:
        return None
    ops = json.loads(raw)["operations"]
    kept = [op for op in ops if op["op"] == "Delete_unrelated_column"]
    if len(kept) != 1:
        return "no_unique_projection"
    columns = kept[0]["keep_columns"]
    if len(columns) < 2 or context["column"] not in columns:
        return "missing_context"
    width = len(sample["table"]["headers"])
    if len(columns) >= width:
        return "no_reduction"
    proposal = {"operations": kept + PLAN_FIXTURE["operations"]}
    candidate = prepare(sample, ReplayModel([proposal]), cfg())
    if candidate["status"] != "prepared" or candidate["metrics"]["repairs"]:
        return "not_executable"
    final = candidate["trace"][-1]["before"]
    original = sample["table"]["rows"]
    if final["row_ids"] != [f"r{i}" for i in range(len(original))] or final["columns"] != columns:
        raise ValueError("Projection changed scope")
    for source, row in zip(original, final["rows"], strict=True):
        if any(row[c] != source[int(c[1:])] for c in columns):
            raise ValueError("Changed source cell")
    if details is not None:
        expanded, reasons = expand(sample, columns)
        details.update(columns=columns, rows=len(original), expanded=expanded, reasons=reasons,
                       full_width=len(expanded) == sample.get("_hitab", {}).get("raw_width", width))
    return "all_rows_preserved"


if __name__ == "__main__":
    from collections import Counter
    root = Path("runs/literature-development-20261210/transfer-retained")
    for ds in DATASETS:
        counts = Counter()
        for s, p, _ in load_cases(root, ds):
            detail = {}
            outcome = projection(s, p, detail)
            if outcome:
                counts[outcome] += 1
            if detail:
                counts["expanded"] += bool(detail["reasons"])
                counts["full_width"] += detail["full_width"]
        print(ds, counts)
