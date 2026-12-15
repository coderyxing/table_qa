"""Describe the frozen outputs by the evidence actually delivered to QA.

No new answer, new route, or hypothetical policy score is computed. References
are used only to describe the frozen scores and the TabFact confusion matrices.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path

from scripts.audit_fresh_budget import audit as audit_budget
from scripts.verify_fresh_validation import ARMS
from tableqa.clustered import paired_accuracy
from tableqa.data import digest, read_jsonl
from tableqa.reporting import freeform_metrics


SEALED = "4db3ea1d3ca4e0631300960a01255fb36ec06043b990d01eb1d9e10514451ae2"
SIZES = {"wikitq": 7, "tabfact": 100, "hitab": 100, "fetaqa": 100}
GROUPS = ("failed_plan", "empty_delivery", "nonempty_delivery")


def boundary(plan, answers, question):
    """The trace describes execution. The initial QA message describes delivery."""
    old, new = answers["original"], answers["improved"]
    if plan["status"] == "failed":
        if old["status"] != "failed" or old["generation_trace"]:
            raise ValueError("Unexpected original answer on planning failure")
        return "failed_plan"
    if plan["status"] != "prepared" or old != new:
        raise ValueError("Unexpected change to a prepared plan")
    final = plan["trace"][-1]
    if final["operation"] != {"op": "abstract"}:
        raise ValueError("Missing final delivery")
    ids = final["after"]["row_ids"]
    message = old["initial_messages"][-1]
    payload = json.loads(message["content"])
    delivered = [row["row_id"] for row in payload["evidence"]["rows"]]
    if (message["role"] != "user" or payload["phase"] != "qa"
            or payload["question"] != question or payload["empty_result"] is not (not delivered)
            or ids != delivered or len(ids) != len(final["after"]["rows"])
            or len(ids) != len(set(ids))):
        raise ValueError("QA evidence does not agree with the execution trace")
    return "nonempty_delivery" if delivered else "empty_delivery"


def confusion(samples, predictions):
    counts = {"tp": 0, "tn": 0, "fp": 0, "fn": 0, "failed_true": 0, "failed_false": 0}
    for sample, pred in zip(samples, predictions, strict=True):
        truth = sample["reference"]
        if type(truth) is not int or truth not in (0, 1):
            raise ValueError("Invalid reference")
        answer = pred["answer"]
        if pred["status"] == "failed":
            counts["failed_true" if truth else "failed_false"] += 1
        elif pred["status"] == "ok" and type(answer) is int and answer in (0, 1):
            counts[("t" if answer == truth else "f") + ("p" if answer else "n")] += 1
        else:
            raise ValueError("Invalid verification answer")
    return counts


def transitions(a, b):
    counts = dict(both_correct=0, both_wrong=0, direct_only=0, improved_only=0)
    for x, y in zip(a, b, strict=True):
        if x not in (0, 1) or y not in (0, 1):
            raise ValueError("Binary scores required")
        if x == y:
            key = "both_correct" if x else "both_wrong"
        else:
            key = "direct_only" if x else "improved_only"
        counts[key] += 1
    return counts


def summarize(ds, samples, predictions, score_vectors, indices):
    rows = [samples[i] for i in indices]
    pred = {name: [predictions[name][i] for i in indices] for name in ARMS}
    info = dict(n=len(rows), ids=[r["id"] for r in rows])
    if not rows:
        return info
    info["failed"] = {name: sum(p["status"] == "failed" for p in ps) for name, ps in pred.items()}
    info["same_response"] = sum(
        (a["status"], a["answer"]) == (b["status"], b["answer"])
        for a, b in zip(pred["direct"], pred["improved"], strict=True))
    if ds == "fetaqa":
        info["metrics"] = {a: {k: v for k, v in freeform_metrics(pred[a], rows).items()
                               if k in ("sacrebleu", "rougeL_f1")} for a in ARMS}
        return info
    scores = {name: [score_vectors[name][i] for i in indices] for name in ARMS}
    info["correct"] = {name: sum(vec) for name, vec in scores.items()}
    info["transitions"] = transitions(scores["direct"], scores["improved"])
    info["paired"] = paired_accuracy(rows, scores["direct"], scores["improved"])
    if ds == "tabfact":
        info["confusion"] = {name: confusion(rows, pred[name]) for name in ARMS}
        for name, c in info["confusion"].items():
            if c["tp"] + c["tn"] != info["correct"][name]:
                raise ValueError("TabFact scores and confusion matrix disagree")
    return info


def analyze(root, ds, policy, expected_sha):
    raw = (root / f"verified-{ds}.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_sha:
        raise ValueError("Verified report changed")
    verified = json.loads(raw)
    cost = audit_budget(root, ds, policy)
    samples = read_jsonl(root / "inputs" / ds / "samples.jsonl")
    if digest(samples) != verified["samples"] or len(samples) != SIZES[ds]:
        raise ValueError("Unexpected samples")
    folder = root / "results" / ds
    partition = {g: [] for g in GROUPS}
    predictions = {a: [] for a in ARMS}
    for i, s in enumerate(samples):
        plan = json.loads((folder / f"plan-{i}.json").read_bytes())
        ans = json.loads((folder / f"answer-{i}.json").read_bytes())
        key = digest([s, policy, "fresh-v1"])
        if (plan["binding"] != key or ans["binding"] != digest([key, plan["result"]])
                or any(r["checksum"] != digest([r["binding"], r["result"]]) for r in [plan, ans])):
            raise ValueError("Changed checkpoint")
        answers = ans["result"]
        partition[boundary(plan["result"], answers, s["question"])].append(i)
        for a in ARMS:
            predictions[a].append(answers[a])
    if (digest(predictions) != verified["predictions"] or digest(verified) != cost["verification"]
            or [samples[i]["id"] for i in partition["failed_plan"]] != verified["triggers"]):
        raise ValueError("Frozen prediction or trigger mismatch")
    scores = verified["results"].get("scores")
    def describe(indices):
        return summarize(ds, samples, predictions, scores, indices)
    total = describe(range(len(samples)))
    groups = {g: describe(indices) for g, indices in partition.items()}
    if ds == "fetaqa":
        for a, k in (("direct", "a"), ("improved", "b")):
            for metric, value in total["metrics"][a].items():
                target = verified["results"]["direct"]["metrics"][metric][k]
                if not math.isclose(value, target, rel_tol=0, abs_tol=1e-12):
                    raise ValueError("Metric mismatch")
            macro = sum(v["n"] * v["metrics"][a]["rougeL_f1"]
                        for v in groups.values() if v["n"]) / total["n"]
            if not math.isclose(macro, total["metrics"][a]["rougeL_f1"], rel_tol=0, abs_tol=1e-12):
                raise ValueError("Incomplete macro score")
    elif total["paired"] != verified["results"]["paired"]["direct"]:
        raise ValueError("Paired outcome mismatch")
    result = dict(report_sha256=expected_sha, total=total, groups=groups)
    if ds == "tabfact":
        result["by_truth"] = {str(t): describe(
            [i for i, s in enumerate(samples) if s["reference"] == t]) for t in (0, 1)}
    return result


def audit(root):
    manifest = (root.parent / "fresh-verified.sha256").read_bytes()
    if hashlib.sha256(manifest).hexdigest() != SEALED:
        raise ValueError("Unrecognized fresh-v1 seal")
    expected = {name: sha for sha, name in (line.split() for line in manifest.decode().splitlines())}
    policy = json.loads(Path("configs/retained_method_20261123.json").read_bytes())
    results = {ds: analyze(root, ds, policy, expected[f"verified-{ds}.json"]) for ds in SIZES}
    return dict(schema="fresh-delivery-boundary-v1", seal=SEALED, descriptive_only=True,
                human_factuality=None, paired_direction="improved minus direct", datasets=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = audit(args.root)
    if args.output.exists():
        if result != json.loads(args.output.read_bytes()):
            raise ValueError("Existing output differs")
    else:
        with args.output.open("x", encoding="utf8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2, allow_nan=False)
    print(digest(result))
