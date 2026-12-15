"""Oracle-linked training diagnostic. Do not export these predicates for inference."""
import json
from decimal import Decimal, InvalidOperation
import re
from collections import Counter
from pathlib import Path

from scripts.audit_hitab_train_cells import classify
from tableqa.data import read_jsonl, digest
from tableqa.hitab_evaluation import OfficialHiTabScorer
from tableqa.hitab_empty_path import alternate


def route(sample):
    if sample["split"] != "train" or sample["dataset"] != "hitab":
        raise ValueError("HiTab train only")
    labels = sample["_supervision"]
    left = labels["linked_cells"]["entity_link"]["left"]
    rows = sample["table"]["rows"]
    refs = {}
    for name, mapping in left.items():
        if "[ANSWER]" in name.upper():
            continue
        if not isinstance(mapping, dict) or len(mapping) != 1:
            return "ambiguous_link"
        (key, value), = mapping.items()
        coord = re.fullmatch(r"\((\d+),\s*(\d+)\)", key)
        if not coord:
            return "invalid_link"
        r, c = map(int, coord.groups())
        if r >= len(rows) or c >= sample["_hitab"]["raw_width"]:
            return "invalid_link"
        literal = rows[r][c]
        if not isinstance(literal, str) or not literal.strip():
            return "unsupported_literal"
        if type(value) in (int, float):
            try:
                if Decimal(literal) != Decimal(str(value)):
                    return "different_literal"
            except InvalidOperation:
                return "unsupported_literal"
        elif value != literal:
            return "different_literal"
        refs[r, c] = literal
    if len(refs) < 2:
        return "insufficient_links"
    if len(refs) > 4:
        return "too_many_links"
    filters = [dict(op="filter", type="text", cmp="eq", column=f"c{c}", value=value)
               for (_, c), value in refs.items()]
    ops = filters + [dict(op="abstract")]
    plan = dict(id=sample["id"], status="prepared", operations=ops)
    clean = {k: sample[k] for k in ("dataset", "id", "table", "_hitab")}
    from tableqa.core import run_plan, TableState
    original, _ = run_plan(TableState.from_table(clean["table"]), ops)
    if original.row_ids:
        return "nonempty_original"
    branch = alternate(clean, plan)
    if branch is None:
        return "no_alternate"
    selected, witness = branch
    key = labels["answer_formulas"][0][1:]
    target = "r" + labels["reference_cells_map"][key].strip("()").split(",")[0].strip()
    if target in selected.row_ids:
        return "selected"
    if target in witness["context_only"]:
        return "context_only"
    return "target_missing"


def audit():
    samples = read_jsonl(Path("runs/hitab-qa-scale-4096-candidate-20261123/sources.jsonl"))
    if digest(samples) != "0c3baf50efe87966659bb426218830a25bbc7c709196c1fdbe3cfcc4daae5eac":
        raise ValueError("Changed training sources")
    scorer = OfficialHiTabScorer(Path("runs/literature-development-20261210/inputs/hitab/official"))
    counts = Counter()
    for s in samples:
        if classify(s, scorer) not in {"unique_literal", "repeated_literal"}:
            counts["other_formula"] += 1
        else:
            counts[route(s)] += 1
    return counts


if __name__ == "__main__":
    print(json.dumps(audit(), indent=2))
