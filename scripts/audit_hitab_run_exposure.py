"""Estimate exposure to regressions before replacing HiTab fallback with a compact plan."""
import json
from pathlib import Path

from tableqa.data import digest, read_jsonl
from tableqa.hitab_evaluation import OfficialHiTabScorer


def audit(root):
    source = root / "inputs/hitab"
    samples = read_jsonl(source / "samples.jsonl")
    lengths = json.loads((root / "hitab-run-lengths-v1.json").read_bytes())
    archive = root / "matrix-recovery-archive/hitab"
    report = json.loads((archive / "report.json").read_bytes())
    records = read_jsonl(archive / "responses.jsonl")
    answers = {item["result"]["id"]: item["result"] for item in records}
    if not (len(records) == len(answers) == report["attempted"] and
            len(samples) == report["n"] and digest(samples) == lengths["samples"]):
        raise ValueError("Unexpected sample set")
    scorer = OfficialHiTabScorer(source / "official")
    groups = {}
    details = []
    for s, row in zip(samples, lengths["rows"], strict=True):
        if row["id"] != s["id"]:
            raise ValueError("Budget row mismatch")
        size, limit = row["lengths"], lengths["limit"]
        pred = answers.get(s["id"])
        if size["original"] > limit:
            if not pred or pred["original_failure"].get("input_tokens") != size["original"]:
                raise ValueError("Unmatched original overflow")
            group = ("still_over" if size["runs"] > limit else
                     "references_fit" if size["references"] <= limit else "runs_only")
        elif pred:
            if pred["original_failure"]["type"] == "ContextLimitError":
                raise ValueError("Unexpected later overflow")
            group = "other_failure"
        else:
            continue
        value = scorer.score(pred["answer"], s["reference"], status=pred["status"])
        details.append(dict(id=s["id"], group=group, fallback=value, lengths=size))
        totals = groups.setdefault(group, dict(n=0, correct=0))
        totals["n"] += 1
        totals["correct"] += value
    if len(details) != len(records) or sum(r["fallback"] for r in details) != report["scores"]["recoveries"]:
        raise ValueError("Recovery scores differ from archive")
    return dict(groups=groups, details=details, lengths=digest(lengths), records=digest(records))


if __name__ == "__main__":
    root = Path("runs/literature-development-20261210")
    result = audit(root)
    print(result["groups"])
    with (root / "hitab-run-exposure-v1.json").open("x", encoding="utf8") as f:
        json.dump(result, f, indent=2)
