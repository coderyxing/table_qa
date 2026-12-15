"""Training-only diagnostic. Never export answer coordinates to inference."""
from collections import Counter
import json
from pathlib import Path
import re

from tableqa.data import digest, read_jsonl
from tableqa.hitab_evaluation import OfficialHiTabScorer


def matrix(sample):
    width = sample["_hitab"]["raw_width"]
    return [row[:width] for row in sample["table"]["rows"]]


def classify(sample, scorer):
    if sample["dataset"] != "hitab" or sample["split"] != "train":
        raise ValueError("Expected HiTab training source")
    labels = sample["_supervision"]
    formulas = labels.get("answer_formulas")
    if not isinstance(formulas, list) or len(formulas) != 1:
        return "other_formula_count"
    match = re.fullmatch(r"=([A-Z]+[1-9][0-9]*)", str(formulas[0]))
    if not match:
        return "other_expression"
    mapping = labels.get("reference_cells_map") or {}
    coord = re.fullmatch(r"\(\s*(\d+)\s*,\s*(\d+)\s*\)", str(mapping.get(match[1])))
    if not coord:
        return "unmapped"
    r, c = map(int, coord.groups())
    rows = matrix(sample)
    if r >= len(rows) or c >= len(rows[r]):
        return "out_of_bounds"
    value = rows[r][c]
    if not str(value).strip() or value is None:
        return "empty"
    if not scorer.score([value], sample["reference"], status="ok"):
        return "mismatch"
    return "unique_literal" if sum(row.count(value) for row in rows) == 1 else "repeated_literal"


def audit(root, train):
    scorer = OfficialHiTabScorer(root / "inputs/hitab/official")
    held = read_jsonl(root / "fresh-v1/inputs/hitab/samples.jsonl")
    ids = {s["table_id"] for s in held}
    matrices = {digest(matrix(s)) for s in held}
    sources = read_jsonl(train / "sources.jsonl")
    records = read_jsonl(train / "records.jsonl")
    counts = Counter()
    for s, record in zip(sources, records, strict=True):
        if (record["source_sample_hash"] != digest(s) or record["id"] != s["id"]
                or record["teacher_chain_supervision"] is not False):
            raise ValueError("Unexpected source binding")
        if s["table_id"] in ids or digest(matrix(s)) in matrices:
            raise ValueError("Validation table overlap")
        counts[classify(s, scorer)] += 1
    return dict(n=len(sources), tables=len({s["table_id"] for s in sources}),
                validation_tables=len(ids), sources=digest(sources), counts=dict(counts))


if __name__ == "__main__":
    print(json.dumps(audit(Path("runs/literature-development-20261210"),
                           Path("runs/hitab-qa-scale-4096-candidate-20261123")), indent=2))
