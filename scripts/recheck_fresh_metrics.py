"""Recompute downloaded fresh-v1 metrics and costs without model access."""
import argparse
import hashlib
import json
from pathlib import Path

from scripts.audit_fresh_budget import audit
from scripts.verify_fresh_validation import ARMS, metrics
from tableqa.data import read_jsonl, digest
from tableqa.freeform_replay import same_freeform_report


def recheck(root, dataset, official, policy):
    raw = (root / f"verified-{dataset}.json").read_bytes()
    report = json.loads(raw)
    cost = audit(root, dataset, policy)
    samples = read_jsonl(root / "inputs" / dataset / "samples.jsonl")
    folder = root / "results" / dataset
    arms = {arm: [] for arm in ARMS}
    triggers = []
    for i, sample in enumerate(samples):
        plan = json.loads((folder / f"plan-{i}.json").read_bytes())["result"]
        preds = json.loads((folder / f"answer-{i}.json").read_bytes())["result"]
        if plan["status"] == "failed":
            triggers.append(sample["id"])
        elif preds["original"] != preds["improved"]:
            raise ValueError("Unexpected change outside recovery")
        for arm in ARMS:
            if preds[arm]["id"] != sample["id"] or preds[arm]["dataset"] != dataset:
                raise ValueError("Misaligned prediction")
            arms[arm].append(preds[arm])
    failures = {arm: sum(p["status"] != "ok" for p in rows) for arm, rows in arms.items()}
    if (triggers != report["triggers"] or failures != report["failed"]
            or digest(arms) != report["predictions"] or digest(report) != cost["verification"]):
        raise ValueError("Report or prediction mismatch")
    local = metrics(samples, arms, official)
    matches = (same_freeform_report(local, report["results"])
               if dataset == "fetaqa" else local == report["results"])
    if not matches:
        raise ValueError("Metric replay mismatch")
    return dict(sha256=hashlib.sha256(raw).hexdigest(), cost=cost)


def seal_batch(root, policy, wiki_official, hitab_official):
    lines = []
    for dataset, count in (("wikitq", 7), ("tabfact", 100), ("hitab", 100), ("fetaqa", 100)):
        official = wiki_official if dataset == "wikitq" else hitab_official
        checked = recheck(root, dataset, official, policy)
        ids = [qid for group in checked["cost"]["groups"].values() for qid in group["ids"]]
        if len(ids) != count or len(set(ids)) != count:
            raise ValueError(f"Unexpected coverage for {dataset}")
        lines.append(f"{checked['sha256']}  verified-{dataset}.json\n")
    with (root.parent / "fresh-verified.sha256").open("x", encoding="ascii", newline="\n") as f:
        f.writelines(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("dataset", choices=("wikitq", "tabfact", "hitab", "fetaqa", "all"))
    parser.add_argument("official", type=Path)
    parser.add_argument("--save-cost", action="store_true")
    parser.add_argument("--hitab-official", type=Path)
    args = parser.parse_args()
    policy = json.loads(Path("configs/retained_method_20261123.json").read_bytes())
    if args.dataset == "all":
        if not args.hitab_official or args.save_cost:
            parser.error("all requires --hitab-official and excludes --save-cost")
        seal_batch(args.root, policy, args.official, args.hitab_official)
        raise SystemExit(0)
    result = recheck(args.root, args.dataset, args.official, policy)
    if args.save_cost:
        with (args.root / f"cost-{args.dataset}-v1.json").open("x", encoding="utf8") as f:
            json.dump(result["cost"], f, indent=2, allow_nan=False)
    print(json.dumps(result, allow_nan=False))
