"""Structural coverage of duration comparisons on training only, without model calls."""
from pathlib import Path
from collections import Counter
import json
import re

from tableqa.data import adapt
from tableqa.core import TableState, ExecutionError
from tableqa.duration_order import track_scope, execute_duration


def audit(root, output=None):
    counts = Counter()
    records = []
    executed = []
    for sample in adapt("wikitq", root/"data/random-split-1-train.tsv", "train", root):
        counts["n"] += 1
        q = sample["question"].casefold()
        if not (re.search(r"\b(track|song)\b", q) and re.search(r"\b(longest|shortest)\b", q)):
            continue
        table = sample["table"]
        scope = track_scope(q, table["headers"])
        record = dict(id=sample["id"], table=sample["table_id"], scope=scope)
        records.append(record)
        if not scope:
            counts["unsupported_scope"] += 1
            continue
        op = dict(op="Select_key_rows", mode="extreme", column=scope["column"],
                  which=scope["which"], numeric_view={"kind":"minutes_seconds"})
        try:
            state, witness = execute_duration(TableState.from_table(table), op)
        except ExecutionError as err:
            record["reason"] = str(err)
            counts["invalid_duration"] += 1
            continue
        if not state.rows or len(witness["extractions"]) != len(table["rows"]):
            raise ValueError("Incomplete evidence")
        key = scope["title"] if scope["field"] == "title" else scope["column"]
        values = [row[key] for row in state.rows]
        executed.append(sample)
        record.update(row_ids=state.row_ids, values=values, reference=sample["reference"])
        counts["executed"] += 1
        counts["literal_matches"] += int(sorted(values) == sorted(sample["reference"]))
    if output is not None and executed:
        from tableqa.data import write_jsonl
        from scripts.run_accuracy_study import score
        output.mkdir(exist_ok=False)
        predictions = [dict(dataset="wikitq", id=r["id"], status="ok", answer=r["values"])
                       for r in records if "values" in r]
        write_jsonl(output/"samples.jsonl", executed)
        write_jsonl(output/"cells/predictions.jsonl", predictions)
        official = Path("runs/chapter3-representation-dev-20261112/raw")
        counts["official_cell_matches"] = sum(score(output, "cells", executed, official)[2])
    return dict(counts=counts, tables=len({r["table"] for r in records if "values" in r}), records=records)


if __name__ == "__main__":
    print(json.dumps(audit(Path("runs/chapter3-accuracy-20261112/wikitq-complete")), ensure_ascii=False))
