"""Offline HiTab development audit. No inference or training exports."""
import json
import re
from collections import Counter
from pathlib import Path

from scripts.run_literature_development import study_inputs
from tableqa.data import digest, read_jsonl
from tableqa.hitab import source_cells
from tableqa.hitab_diagnostics import evidence_coverage
from tableqa.hitab_evaluation import OfficialHiTabScorer
from tableqa.hitab_pipeline import qa_messages
from tableqa.representation import restored_rows


def audit(root, transfer):
    scorer = OfficialHiTabScorer(root / "inputs/hitab/official")
    d = root / "transfer-retained" if transfer else root
    samples, plans, _ = study_inputs(d / "inputs", "hitab")
    path = d if transfer else d / "verified-download"
    predictions = read_jsonl(path / "gpu-hitab/predictions.jsonl")
    counts = Counter()
    correct = Counter()
    for sample, plan, record in zip(samples, plans, predictions, strict=True):
        pred = record["baseline"]
        if not (sample["id"] == plan["id"] == pred["id"] and sample["split"] == "validation"
                and pred["common_preparation_hash"] == digest(plan)):
            raise ValueError("Unbound development trajectory")
        formulas = sample["_supervision"]["answer_formulas"]
        if not formulas or len(formulas) != 1 or not re.fullmatch(r"=[A-Z]+[1-9][0-9]*", str(formulas[0])):
            counts["other_formula"] += 1
            continue
        if plan["status"] != "prepared":
            counts["failed_plan"] += 1
            continue
        rows = restored_rows(sample, plan)
        messages = qa_messages(sample, rows)
        if messages != pred["initial_messages"]:
            raise ValueError("QA prompt changed")
        coverage = evidence_coverage(sample, plan, messages)
        if len(coverage["reference_cells"]) != 1 or coverage["invalid_annotations"]:
            raise ValueError("Ambiguous annotation")
        if coverage["all_references_directly_visible"]:
            group = "visible"
        elif not rows:
            group = "empty"
        else:
            row, col = coverage["reference_cells"][0].split(":")
            lineage = {cell for item in rows for ref in item["source_cells"]
                       for cell in source_cells(sample, ref) if cell.startswith("r")}
            same_row = any(cell.startswith(row + ":") for cell in lineage)
            same_col = any(cell.endswith(":" + col) for cell in lineage)
            group = f"missing_row_present_{same_row}_col_present_{same_col}"
        counts[group] += 1
        correct[group] += scorer.score(pred["answer"], sample["reference"], status=pred["status"])
    return dict(n=len(samples), counts=dict(counts), correct=dict(correct))


if __name__ == "__main__":
    root = Path("runs/literature-development-20261210")
    for transfer in (False, True):
        print("transfer" if transfer else "development", audit(root, transfer))
