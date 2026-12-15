"""Reproduce the empty-filter development analysis without accessing confirmation data."""
from collections import Counter
import json
from pathlib import Path

from tableqa.data import digest, read_jsonl
from tableqa.filter_witnesses import comparison_candidate, filter_witnesses


def audit(samples, archive):
    if len(samples) != 100 or digest(samples) != archive["sample_hash"]:
        raise ValueError("Unmatched development samples")
    counts = Counter()
    candidates = []
    for sample, case in zip(samples, archive["cases"], strict=True):
        if sample["id"] != case["id"] or sample["question"] != case["question"]:
            raise ValueError("Development case mismatch")
        record = case["groups"]["B0"]
        if record["preparation_status"] != "prepared" or record["evidence_rows"] != 0:
            continue
        counts["empty"] += 1
        table, operations = sample["table"], record["operations"]
        witness = filter_witnesses(table, operations)
        if not witness:
            continue
        counts["filter_only"] += 1
        counts["all_individually_matched"] += all(m["row_ids"] for m in witness["independent_matches"])
        counts["expanded"] += len(witness["diagnostic_rows"]) > len(witness["previous_rows"])
        proposal = comparison_candidate(sample["question"], table, operations)
        if proposal:
            candidates.append(dict(id=sample["id"], candidate=proposal, original_correct=record["correct"]))
    return dict(samples=digest(samples), source=digest(archive), counts=counts, cases=candidates)


if __name__ == "__main__":
    root = Path("runs/clause-collection-server-ready-20261203/prefix100-training-handoff-20261208")
    path = Path("runs/accuracy-qa-scale-4096-20261115/final-verified/tabfact/development/samples.jsonl")
    results = audit(read_jsonl(path), json.loads((root/"seed42-trajectory-audit.json").read_bytes()))
    print(json.dumps(results, ensure_ascii=False, indent=2))
