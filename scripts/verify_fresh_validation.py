"""Replay fresh-v1 model calls and score every frozen table, including failures."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.run_accuracy_study import score
from scripts.run_fresh_validation import compare, checkpoint, prepare_selected, cfg
from scripts.verify_representation_study import Recorded, stable_equal, trace_equal, metric_equal
from tableqa.clustered import paired_accuracy, paired_freeform
from tableqa.data import digest, read_jsonl, write_jsonl
from tableqa.hitab_evaluation import OfficialHiTabScorer
from tableqa.evaluation import diagnostic_score

ARMS = ("original", "direct", "improved")


def equal(actual, saved, direct=False):
    stable_equal(actual, saved, ("id", "dataset", "status", "failure", "operations",
                                 "answer", "initial_messages", "failure_stage", "failed_plan",
                                 "study"))
    if not direct:
        stable_equal(actual, saved, ("common_preparation_hash",))
    trace_equal(actual["generation_trace"], saved["generation_trace"])
    metric_equal(actual["metrics"], saved["metrics"])


def replay(sample, plan, results, policy, teacher, qa):
    if not __debug__:
        raise RuntimeError("Replay requires assertions")
    model = Recorded(plan["generation_trace"], teacher)
    equal(prepare_selected(sample, model, cfg(), policy), plan)
    model.finished()
    failed = plan["status"] == "failed"
    if not failed and results["improved"] != results["original"]:
        raise ValueError("Untriggered prediction changed")
    calls = ARMS if failed else ARMS[:2]
    model = Recorded([entry for arm in calls for entry in results[arm]["generation_trace"]], qa)
    regenerated = compare(sample, plan, model, policy)
    model.finished()
    for arm in ARMS:
        equal(regenerated[arm], results[arm], direct=arm == "direct")


def metrics(samples, arms, official):
    ds = samples[0]["dataset"]
    if ds == "fetaqa":
        return {arm: paired_freeform(samples, arms[arm], arms["improved"]) for arm in ARMS[:2]}
    if ds == "wikitq":
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            write_jsonl(folder / "samples.jsonl", samples)
            values = {}
            for arm in ARMS:
                write_jsonl(folder / arm / "predictions.jsonl", arms[arm])
                values[arm] = score(folder, arm, samples, official)[2]
    else:
        metric = diagnostic_score
        if ds == "hitab":
            scorer = OfficialHiTabScorer(official)
            def metric(row, sample):
                return scorer.score(row["answer"], sample["reference"], status=row["status"])
        values = {arm: [metric(r, s) for r, s in zip(arms[arm], samples, strict=True)] for arm in ARMS}
    return dict(scores=values, paired={arm: paired_accuracy(samples, values[arm], values["improved"])
                                       for arm in ARMS[:2]})


def verify(root, ds, official, policy, teacher, qa):
    inputs = root / "inputs"
    samples = read_jsonl(inputs / ds / "samples.jsonl")
    if digest(samples) != json.loads((inputs / "bindings.json").read_text())[ds]:
        raise ValueError("Inputs changed")
    folder = root / "results" / ds
    expected = {f"{name}-{i}.json" for name in ("plan", "answer") for i in range(len(samples))}
    if {p.name for p in folder.glob("*.json")} != expected:
        raise ValueError("Missing or unexpected checkpoint")
    arms = {arm: [] for arm in ARMS}
    failures = []
    for i, s in enumerate(samples):
        def missing():
            raise ValueError("Checkpoint disappeared")
        key = digest([s, policy, "fresh-v1"])
        plan = checkpoint(folder / f"plan-{i}.json", key, missing)
        predictions = checkpoint(folder / f"answer-{i}.json", digest([key, plan]), missing)
        replay(s, plan, predictions, policy, teacher, qa)
        if plan["status"] == "failed":
            failures.append(s["id"])
        for arm in ARMS:
            arms[arm].append(predictions[arm])
    return dict(dataset=ds, n=len(samples), samples=digest(samples), policy=digest(policy),
                predictions=digest(arms), triggers=failures, ids=[s["id"] for s in samples],
                failed={arm: sum(r["status"] != "ok" for r in arms[arm]) for arm in ARMS},
                results=metrics(samples, arms, official))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("dataset")
    parser.add_argument("official", type=Path)
    args = parser.parse_args()
    from transformers import AutoTokenizer
    policy = json.loads(Path("configs/retained_method_20261123.json").read_text(encoding="utf8"))
    def tokenizer(spec):
        return AutoTokenizer.from_pretrained(spec["model"], local_files_only=True)
    report = verify(args.root, args.dataset, args.official, policy, tokenizer(policy["teacher_model"]),
                    tokenizer(policy["qa_models"][args.dataset]))
    with (args.root / f"verified-{args.dataset}.json").open("x", encoding="utf8") as f:
        json.dump(report, f, indent=2, allow_nan=False)

