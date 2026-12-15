"""Verify frozen historical QA and measure incremental effects over matrix recovery."""
import argparse
import hashlib
import json
from pathlib import Path

from scripts import run_hitab_empty_paths, run_fetaqa_parallel, run_hitab_axis_support
from scripts.historical_controls import historical
from tableqa.clustered import paired_accuracy, paired_freeform
from tableqa.data import digest
from tableqa.freeform_replay import same_freeform_report
from tableqa.hitab_evaluation import OfficialHiTabScorer

PILOTS = {
    "empty": (run_hitab_empty_paths, "hitab", "hitab-empty-paths-v1", "empty-path-answers-v1"),
    "parallel": (run_fetaqa_parallel, "fetaqa", "fetaqa-parallel-v1", "parallel-answers-v1"),
    "support": (run_hitab_axis_support, "hitab", "hitab-axis-support-v1", "axis-support-answers-v1"),
}


def replacement(controls, samples, plans, changed):
    """An intervention on a prepared plan must leave all recovery cases untouched."""
    if not changed or len(samples) != len(controls) or len(plans) != len(samples):
        raise ValueError("Missing samples or predictions")
    predictions = controls.copy()
    costs = dict(calls=0, retries=0, input_tokens=0, output_tokens=0)
    for i, new in changed:
        if type(i) is not int or not 0 <= i < len(samples) or predictions[i] is not controls[i]:
            raise ValueError("Duplicate or out of range")
        s, p = samples[i], plans[i]
        if (p["status"] != "prepared" or new is controls[i] or s["id"] != p["id"]
                or s["id"] != controls[i]["id"] or new["id"] != s["id"]
                or new["dataset"] != s["dataset"] or new["common_preparation_hash"] != digest(p)):
            raise ValueError("Bad intervention target")
        trace = new["generation_trace"]
        if not 1 <= len(trace) <= 2 - p["metrics"]["repairs"]:
            raise ValueError("Invalid call count")
        costs["calls"] += len(trace)
        costs["retries"] += len(trace) - 1
        for key in ("input_tokens", "output_tokens"):
            counts = [(x.get("response") or {}).get(key) for x in trace]
            if any(type(n) is not int or n < 0 for n in counts):
                raise ValueError("Measured token counts required")
            actual = sum(counts)
            if actual != new["metrics"]["qa"][key]:
                raise ValueError("Prompt accounting mismatch")
            costs[key] += actual
        predictions[i] = new
    return predictions, costs


def checkpoints(root, pilot, batch, manifest):
    folder = root / PILOTS[pilot][3]
    if pilot == "parallel":
        cases = manifest[batch]["cases"]
        arms = ("parallel",)
    elif pilot == "empty":
        cases = manifest[batch]["rows"]
        arms = ("matched", "context")
    else:
        cases = manifest["batches"][batch]
        arms = run_hitab_axis_support.ARMS
    for arm in arms:
        changed = []
        for case in cases:
            i = case["index"]
            suffix = "" if pilot == "parallel" else "-" + arm
            doc = json.loads((folder / f"{batch}-{i}{suffix}.json").read_bytes())
            new = doc["result"]
            if (doc["checksum"] != digest([doc["binding"], new]) or new["id"] != case["id"]
                    or new["common_preparation_hash"] != case["plan"]
                    or digest(new["initial_messages"]) != (case["prompt"] if pilot == "parallel"
                                                         else case["prompts"][arm])):
                raise ValueError("Inconsistent saved prediction")
            changed.append((i, new))
        yield arm, changed


def compare(root, pilot, verified):
    _, dataset, name, _ = PILOTS[pilot]
    manifest = json.loads((root / (name + ".json")).read_bytes())
    policy = json.loads(Path("configs/retained_method_20261123.json").read_bytes())
    if verified["phase"] != "score":
        raise ValueError("Real replay required")
    scorer = OfficialHiTabScorer(root / "inputs/hitab/official") if dataset == "hitab" else None
    report = dict(pilot=pilot, protocol=digest(manifest), replay=digest(verified), batches={})
    for batch in ("development", "transfer"):
        samples, plans, _, controls, base = historical(root, batch, dataset, policy)
        rows = dict(parent=digest(controls), recovered_attempts=base["attempted"], arms={})
        report["batches"][batch] = rows
        def scores(preds):
            return [scorer.score(p["answer"], s["reference"], status=p["status"])
                    for s, p in zip(samples, preds, strict=True)]
        if scorer:
            old = scores(controls)
            if sum(old) != base["scores"]["candidate_correct"]:
                raise ValueError("Changed historical accuracy")
        for arm, changed in checkpoints(root, pilot, batch, manifest):
            preds, cost = replacement(controls, samples, plans, changed)
            summary = dict(cost=cost, indices=[i for i, _ in changed], result=digest(preds))
            rows["arms"][arm] = summary
            if scorer:
                new = scores(preds)
                pair = paired_accuracy(samples, old, new)
                if pilot == "support" and pair != verified["batches"][batch]["paired"][arm]:
                    raise ValueError("Server accuracy mismatch")
                summary.update(paired=pair, gains=[i for i, _ in changed if new[i] > old[i]],
                               losses=[i for i, _ in changed if new[i] < old[i]])
            else:
                pair = paired_freeform(samples, controls, preds)
                for key, item in pair["metrics"].items():
                    if abs(item["a"] - base["scores"]["candidate"][key]) > 1e-9:
                        raise ValueError("Changed historical freeform metric")
                summary.update(paired=pair)
    if scorer:
        scorer.verify_sources()
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("pilot", choices=PILOTS)
    parser.add_argument("server_score", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError("Use replay with Python assertions enabled")
    from transformers import AutoTokenizer
    cache = Path("runs/hitab-extension-20261117/qa-tokenizer")
    for name, f in json.loads((cache / "verification.json").read_bytes())["files"].items():
        if hashlib.sha256((cache / name).read_bytes()).hexdigest() != f["sha256"]:
            raise ValueError("Local tokenizer changed")
    tokenizer = AutoTokenizer.from_pretrained(cache, local_files_only=True)
    actual = PILOTS[args.pilot][0].run(args.root, "score", tokenizer)
    server = json.loads(args.server_score.read_bytes())
    matches = same_freeform_report(actual, server) if args.pilot == "parallel" else actual == server
    if not matches:
        raise ValueError("Server replay and local replay differ")
    report = compare(args.root, args.pilot, actual)
    if args.output.exists():
        if report != json.loads(args.output.read_bytes()):
            raise ValueError("Output already exists with different results")
    else:
        with args.output.open("x", encoding="utf8") as f:
            json.dump(report, f, indent=2, allow_nan=False)
    print(digest(report))


if __name__ == "__main__":
    main()
