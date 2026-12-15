"""Training-only coverage audit. Score literal denotations as a diagnostic."""
from pathlib import Path
import json

from tableqa.data import adapt
from tableqa.frequency_scope import frequency_evidence


def audit(root):
    records = []
    total = 0
    for s in adapt("wikitq", root/"data/random-split-1-train.tsv", "train", root):
        total += 1
        evidence = frequency_evidence(s["question"], s["table"])
        if evidence is None:
            continue
        exact = sorted(evidence["winners"]) == sorted(s["reference"])
        records.append(dict(id=s["id"], table=s["table_id"], question=s["question"],
                            exact=exact, evidence=evidence))
    return dict(n=total, covered=len(records), literal_matches=sum(r["exact"] for r in records),
                tables=len({r["table"] for r in records}), records=records)


if __name__ == "__main__":
    result = audit(Path("runs/chapter3-accuracy-20261112/wikitq-complete"))
    print({k:v for k,v in result.items() if k!="records"})
    with Path("runs/literature-development-20261210/frequency-train-audit.json").open("x",encoding="utf8") as f:
        json.dump(result,f,indent=2)
