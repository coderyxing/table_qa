"""Audit delivered QA payloads in the four historical transfer cohorts."""
from collections import Counter
import json
from pathlib import Path

from scripts.run_failure_readout import load_cases, DATASETS
from tableqa.data import digest
from tableqa.mention_witnesses import mention_witnesses, comparison_steps


def audit(root, ds):
    cases = load_cases(root, ds)
    report = json.loads((root/ds/"report.json").read_bytes())
    if digest(cases) != report["cases_hash"] or len(cases) != 100:
        raise ValueError("Archive mismatch")
    counts, details = Counter(), []
    for sample, plan, pred in cases:
        if plan["status"] != "prepared":
            counts["plan_failed"] += 1
            continue
        if not pred["generation_trace"]:
            counts["no_qa"] += 1
            continue
        payload = json.loads(pred["generation_trace"][0]["messages"][1]["content"])
        if payload["question"] != sample["question"]:
            raise ValueError("Question changed")
        links = mention_witnesses(sample["question"], sample["table"], payload,
                                  sample.get("_hitab",{}).get("raw_width"))
        missing = [link for link in links if not link["visible"]]
        if not links:
            kind = "no_link"
        elif not missing:
            kind = "visible"
        elif payload["empty_result"]:
            kind = "lost_empty"
        else:
            for link in missing:
                link["comparison_steps"] = comparison_steps(link, plan["trace"])
            kind = "prior_scope" if all(link["comparison_steps"] for link in missing) else "other_nonempty"
        counts[kind] += 1
        if missing:
            details.append(dict(id=sample["id"], kind=kind, links=links))
    return dict(source=report["cases_hash"], counts=counts, details=details)


if __name__ == "__main__":
    root = Path("runs/literature-development-20261210/transfer-retained")
    out = {ds:audit(root,ds) for ds in DATASETS}
    for ds,val in out.items():
        print(ds,val["counts"])
    with (root.parent/"mention-audit-v2.json").open("x",encoding="utf8") as f:
        json.dump(out,f,indent=2,ensure_ascii=False)
