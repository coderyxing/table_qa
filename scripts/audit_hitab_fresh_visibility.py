"""Post-validation diagnostic only. Never used to choose a prediction."""
from collections import Counter
import json
from pathlib import Path

from scripts.recheck_fresh_metrics import recheck, read_jsonl
from tableqa.hitab_diagnostics import evidence_coverage
from tableqa.representation import restored_rows


def audit(root):
    policy = json.loads(Path("configs/retained_method_20261123.json").read_bytes())
    checked = recheck(root, "hitab", root.parent / "inputs/hitab/official", policy)
    if checked["sha256"] != "1d08d8257ff782aab0e04a2f1fe2d7966b4cb19eb3a41d292c93a9fa20dbce71":
        raise ValueError("Expected frozen HiTab report")
    scores = json.loads((root / "verified-hitab.json").read_bytes())["results"]["scores"]
    samples = read_jsonl(root / "inputs/hitab/samples.jsonl")
    folder = root / "results/hitab"
    rows = []
    counts = {}
    for i, sample in enumerate(samples):
        plan = json.loads((folder / f"plan-{i}.json").read_bytes())["result"]
        pred = json.loads((folder / f"answer-{i}.json").read_bytes())["result"]["improved"]
        a, b = scores["direct"][i], scores["improved"][i]
        outcome = {(1, 0): "loss", (0, 1): "gain", (1, 1): "both", (0, 0): "neither"}[a, b]
        group = "fallback"
        detail = {}
        if plan["status"] == "prepared":
            messages = pred["initial_messages"]
            call = pred["generation_trace"][0]
            if call["messages"] != messages or call["response"] is None:
                raise ValueError("Unverified QA delivery")
            detail = evidence_coverage(sample, plan, messages)
            visible = detail["all_references_directly_visible"]
            group = {True: "visible", False: "missing", None: "unknown"}[visible]
            if not restored_rows(sample, plan):
                group += "_empty"
        counts.setdefault(group, Counter())[outcome] += 1
        rows.append(dict(index=i, id=sample["id"], outcome=outcome, group=group, evidence=detail))
    return dict(report=checked["sha256"], diagnostic_only=True, counts=counts, rows=rows)


if __name__ == "__main__":
    root = Path("runs/literature-development-20261210/fresh-v1")
    report = audit(root)
    print(json.dumps(report["counts"], indent=2))
    with (root / "hitab-visibility-v1.json").open("x", encoding="utf8") as f:
        json.dump(report, f, indent=2)
