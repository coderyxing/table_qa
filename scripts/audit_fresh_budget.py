"""Attribute verified fresh-v1 outcomes to predeclared first-turn budget strata."""
import hashlib
import json
from pathlib import Path

from scripts.verify_fresh_validation import ARMS, checkpoint, digest, read_jsonl


BUDGET_SHA = "f335fa133870932b6dca2a79e9e9ec1f86584ef7058828e848e21afeb7e4913b"


def check_prompt(record, spec, field, limit):
    call = record["generation_trace"][0]
    if record["id"] != spec["id"] or digest(call["messages"]) != spec[field + "_hash"]:
        raise ValueError("First prompt or ID changed")
    overflow = spec[field] > limit
    if overflow != str(call.get("error")).startswith("ContextLimitError:"):
        raise ValueError("Unexpected first-turn context outcome")
    if overflow:
        if call["response"] is not None or record["status"] != "failed":
            raise ValueError("Overflow produced a prediction")
    elif call["response"] is not None and call["response"]["input_tokens"] != spec[field]:
        raise ValueError("Tokenizer count changed")
    return overflow


def classify(plan, predictions, spec, summary):
    over = check_prompt(plan, spec, "planner", summary["planner"]["limit"])
    direct_over = check_prompt(predictions["direct"], spec, "direct", summary["direct"]["limit"])
    if plan["status"] == "failed":
        check_prompt(predictions["improved"], spec, "direct", summary["direct"]["limit"])
        kind = "first_overflow" if over else "other_plan_failure"
    else:
        if predictions["original"] != predictions["improved"]:
            raise ValueError("Fallback outside failed planning")
        kind = "prepared"
    return kind, direct_over


def audit(root, ds, policy):
    raw = (root / "first-turn-budget.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != BUDGET_SHA:
        raise ValueError("Budget file changed")
    budget = json.loads(raw)[ds]
    report = json.loads((root / f"verified-{ds}.json").read_text(encoding="utf8"))
    samples = read_jsonl(root / "inputs" / ds / "samples.jsonl")
    if not (digest(samples) == budget["samples"] == report["samples"]
            and report["policy"] == digest(policy) and report["dataset"] == ds
            and report["ids"] == [s["id"] for s in samples] and report["n"] == len(samples)
            and policy["qa_adapter_hashes"][ds] == budget["adapter"]):
        raise ValueError("Verification binding changed")
    groups = {}
    arms = {a: [] for a in ARMS}
    scores = report["results"].get("scores")
    folder = root / "results" / ds
    def missing():
        raise ValueError("Missing checkpoint")
    for i, (sample, spec) in enumerate(zip(samples, budget["prompts"], strict=True)):
        key = digest([sample, policy, "fresh-v1"])
        plan = checkpoint(folder / f"plan-{i}.json", key, missing)
        pred = checkpoint(folder / f"answer-{i}.json", digest([key, plan]), missing)
        kind, direct_over = classify(plan, pred, spec, budget["summary"])
        group = groups.setdefault(kind, {"ids": [], "direct_overflow": 0,
                                         "failures": dict.fromkeys(ARMS, 0)})
        group["ids"].append(sample["id"])
        group["direct_overflow"] += int(direct_over)
        for arm in ARMS:
            arms[arm].append(pred[arm])
            group["failures"][arm] += int(pred[arm]["status"] != "ok")
            if scores is not None:
                group.setdefault("correct", dict.fromkeys(ARMS, 0))[arm] += scores[arm][i]
    if digest(arms) != report["predictions"]:
        raise ValueError("Prediction binding changed")
    return dict(dataset=ds, verification=digest(report), groups=groups)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("dataset")
    args = parser.parse_args()
    policy = json.loads(Path("configs/retained_method_20261123.json").read_text(encoding="utf8"))
    print(json.dumps(audit(args.root, args.dataset, policy), indent=2))
