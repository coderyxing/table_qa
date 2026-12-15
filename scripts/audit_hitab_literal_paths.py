"""Evaluate a public-only HiTab locator before consulting training annotations."""
import json
from collections import Counter
from pathlib import Path

from scripts.audit_hitab_linked_paths import route
from scripts.audit_hitab_train_cells import classify
from tableqa.data import digest, read_jsonl
from tableqa.hitab_evaluation import OfficialHiTabScorer
from tableqa.hitab_literal_paths import locate


def audit():
    samples = read_jsonl(Path("runs/hitab-qa-scale-4096-candidate-20261123/sources.jsonl"))
    if digest(samples) != "0c3baf50efe87966659bb426218830a25bbc7c709196c1fdbe3cfcc4daae5eac":
        raise ValueError("Training sources changed")
    scorer = OfficialHiTabScorer(Path("runs/literature-development-20261210/inputs/hitab/official"))
    groups = {}
    for s in samples:
        result = locate(s["question"], s["table"], s["_hitab"])
        if classify(s, scorer) in {"unique_literal", "repeated_literal"}:
            group = route(s)
        else:
            group = "other_formula"
        counts = groups.setdefault(group, Counter())
        counts["n"] += 1
        if not result:
            continue
        counts["triggered"] += 1
        counts["delivered_rows"] += len(result["matched"]) + len(result["context"])
        if group == "other_formula":
            continue
        labels = s["_supervision"]
        coord = labels["reference_cells_map"][labels["answer_formulas"][0][1:]]
        target = "r" + coord.strip("()").split(",")[0].strip()
        if target in result["matched"]:
            counts["matched"] += 1
        elif target in result["context"]:
            counts["context"] += 1
        else:
            counts["missing"] += 1
    return groups


if __name__ == "__main__":
    groups = audit()
    print(json.dumps(groups, indent=2))
    print(sum(groups.values(), Counter()))
