"""Retrospective TabFact readout audit. No prediction routing or training."""
from collections import Counter
import json
from pathlib import Path
from zipfile import ZipFile

from tableqa.data import digest, read_jsonl


def audit(root):
    def load(name):
        return json.loads((root / name).read_bytes())

    with ZipFile(root / "training-handoff.zip") as z:
        train = [json.loads(line) for line in z.read("training-data/B0.jsonl").splitlines()]
    if len({x["sample"]["id"] for x in train}) != len(train) or len(train) != 71:
        raise ValueError("Unexpected training set")
    counts = Counter()
    for x in train:
        payload = json.loads(x["qa_messages"][1]["content"])
        label = json.loads(x["qa_target"])["answer"]
        if str(x["sample"]["reference"]) != str(label) or x["sample"]["split"] != "train":
            raise ValueError("Training target mismatch")
        if payload["empty_result"] != (not payload["evidence"]["rows"]):
            raise ValueError("Inconsistent empty flag")
        counts[f"empty={payload['empty_result']},target={label}"] += 1

    dev = load("seed42-trajectory-audit.json")
    cross = load("seed42-evidence-crossover-verified.json")
    groups = {}
    if len({x["id"] for x in dev["cases"]}) != 100 or len(dev["cases"]) != 100:
        raise ValueError("Bad development denominator")
    for x, pair in zip(dev["cases"], cross["rows"], strict=True):
        b = x["groups"]["B0"]
        if x["id"] != pair["id"]:
            raise ValueError("Crossed rows out of order")
        if b["preparation_status"] == "failed":
            key = "failed"
        else:
            key = "empty" if b["evidence_rows"] == 0 else "nonempty"
            if pair["chain_executed"] != b["correct"]:
                raise ValueError("Score mismatch")
        g = groups.setdefault(key, Counter())
        g["n"] += 1
        for field in ("chain_full", "answer_only_full", "chain_executed", "answer_only_executed"):
            if key == "failed" and field.endswith("_executed"):
                continue
            if pair[field] not in (0, 1):
                raise ValueError("Missing binary score")
            g[field] += int(pair[field])
        if b["answer_status"] == "ok":
            g["predicted_true"] += int(b["answer"])
    confirm = load("seed42-independent-confirmation/verified.json")
    samples = read_jsonl(root / "seed42-independent-confirmation/samples.jsonl")
    if digest(samples) != confirm["protocol"]["samples_hash"] or len(samples) != 100:
        raise ValueError("Confirmation inputs changed")
    labels = {}
    for sample, row in zip(samples, confirm["report"]["rows"], strict=True):
        if sample["id"] != row["id"] or sample["table_id"] != row["table_id"]:
            raise ValueError("Confirmation identity changed")
        g = labels.setdefault(str(sample["reference"]), Counter())
        g["n"] += 1
        for arm in ("chain", "answer_only"):
            g[arm] += row[arm]
    return dict(training=counts, development=groups, confirmation_by_reference=labels,
                sources=[digest(x) for x in (train, dev, cross, confirm)])


if __name__ == "__main__":
    root = Path("runs/clause-collection-server-ready-20261203/prefix100-training-handoff-20261208")
    print(json.dumps(audit(root), indent=2))
