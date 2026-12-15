"""Paired HiTab development pilot. Only the first-turn overflow route changes."""
import argparse
import json
import os
from pathlib import Path

from scripts.check_hitab_budget_planner import MeasuredLengths
from scripts.run_fresh_validation import (
    FIXTURE, PLAN_FIXTURE, ReplayModel, cfg, checkpoint, digest, make_model,
    model_config_for, read_jsonl, verify_qa_adapter,
)
from scripts.run_literature_development import study_inputs
from tableqa.failure_readout import recover
from tableqa.hitab_budget_planner import prepare
from tableqa.hitab_evaluation import OfficialHiTabScorer
from tableqa.hitab_pipeline import answer
from tableqa.clustered import paired_accuracy


def verify_pair(sample, plan, result, teacher, qa):
    from scripts.verify_fresh_validation import Recorded, equal
    if not __debug__:
        raise RuntimeError("Replay requires assertions")
    planner = Recorded(plan["generation_trace"], teacher)
    rebuilt = prepare(sample, planner, cfg(), teacher)
    planner.finished()
    equal(rebuilt, plan)
    for field in ("first_turn", "method_hash"):
        if rebuilt[field] != plan[field]:
            raise ValueError("Changed planning protocol")
    reader = Recorded(result["generation_trace"], qa)
    # Preserve the original elapsed times in the preparation hash.
    equal(readout(sample, plan, reader), result)
    reader.finished()


def cohort(root, policy):
    samples, plans, _ = study_inputs(root / "inputs", "hitab")
    base = [x["baseline"] for x in read_jsonl(root / "verified-download/gpu-hitab/predictions.jsonl")]
    archive = root / "matrix-recovery-archive/hitab"
    report = json.loads((archive / "report.json").read_bytes())
    recovery = read_jsonl(archive / "responses.jsonl")
    answers = {x["result"]["id"]: x["result"] for x in recovery}
    sizes = json.loads((root / "hitab-run-lengths-v1.json").read_bytes())
    cases = list(zip(samples, plans, base, strict=True))
    if (len(cases) != 100 or digest(cases) != report["cases_hash"]
            or digest(samples) != sizes["samples"] or digest(policy) != sizes["policy"]
            or sizes["limit"] != 3584 or len(answers) != len(recovery)):
        raise ValueError("Development archive mismatch")
    rows = []
    for (s, plan, pred), row in zip(cases, sizes["rows"], strict=True):
        if s["split"] != "validation" or s["id"] != row["id"] or pred["id"] != s["id"]:
            raise ValueError("Unexpected source")
        if plan["status"] == "failed":
            pred = answers.pop(s["id"])
            if pred["failed_plan"] != digest(plan):
                raise ValueError("Unbound recovery")
        lengths = row["lengths"]
        eligible = lengths["original"] > 3584 >= lengths["runs"]
        if eligible and plan["failure"]["type"] != "ContextLimitError":
            raise ValueError("Expected first-turn overflow")
        rows.append((s, row, pred, eligible))
    if answers or sum(x[3] for x in rows) != 18:
        raise ValueError("Changed cohort")
    return rows, report["adapter"]


def readout(sample, plan, model):
    if plan["status"] == "failed":
        return recover(sample, plan, model, cfg())
    if plan["status"] != "prepared":
        raise ValueError("Unknown plan status")
    return answer(sample, plan, model, cfg())


def run(root, phase):
    policy = json.loads(Path("configs/retained_method_20261123.json").read_bytes())
    rows, adapter = cohort(root, policy)
    scorer = OfficialHiTabScorer(root / "inputs/hitab/official")
    folder = root / "hitab-axis-pilot-v1"
    if phase == "score":
        expected = {f"{stage}-{i}.json" for i, row in enumerate(rows) if row[3]
                    for stage in ("plan", "answer")}
        if {p.name for p in folder.glob("*.json")} != expected:
            raise ValueError("Missing or unexpected pilot checkpoints")
        from transformers import AutoTokenizer
        teacher, qa = [AutoTokenizer.from_pretrained(spec["model"], local_files_only=True)
                       for spec in (policy["teacher_model"], policy["qa_models"]["hitab"])]
    key = digest(["axis-pilot-v1", rows, policy, adapter])
    if key != "e43ab721e1d7bdb3872a83488c7d4d08a9d7c96441afecb3f0bc08d71b42324d":
        raise ValueError("Changed development inputs, control predictions or policy")
    if phase in ("plan", "answer"):
        import torch
        if torch.cuda.device_count() != 1 or not os.environ.get("CUDA_VISIBLE_DEVICES", "").startswith("GPU-"):
            raise ValueError("Require one UUID-bound GPU")
        if verify_qa_adapter(rows[0][0], policy) != adapter:
            raise ValueError("Changed QA adapter")
        folder.mkdir(exist_ok=True)
    model = None

    def backend():
        nonlocal model
        if phase not in ("plan", "answer"):
            raise ValueError("Read-only mode cannot regenerate a checkpoint")
        if model is None:
            model = make_model(model_config_for(rows[0][0], "prepare" if phase == "plan" else "answer", policy))
        return model

    def score(s, result):
        if result["id"] != s["id"]:
            raise ValueError("Wrong answer identity")
        return scorer.score(result["answer"], s["reference"], status=result["status"])

    control = [score(s, pred) for s, _, pred, _ in rows]
    if sum(control) != 60:
        raise ValueError("Changed control score")
    candidate = control.copy()
    costs = []
    for i, (s, row, _, eligible) in enumerate(rows):
        if not eligible:
            continue
        path = folder / f"plan-{i}.json"
        if phase == "fixture":
            p = prepare(s, ReplayModel([PLAN_FIXTURE]), cfg(), MeasuredLengths(row))
        else:
            if phase != "plan" and not path.exists():
                raise ValueError("Missing plan")
            p = checkpoint(path, digest([key, i]), lambda: prepare(s, backend(), cfg(), backend().tokenizer))
        first = p["first_turn"]
        if (p["id"] != s["id"] or first["route"] != "runs"
                or first["prompt_hash"] != row["prompt_hashes"]["runs"]
                or first["original"] != row["lengths"]["original"] or first["packed"] != row["lengths"]["runs"]):
            raise ValueError("Changed first turn")
        if phase == "fixture":
            failed = prepare(s, ReplayModel([{}, {}]), cfg(), MeasuredLengths(row))
            if p["status"] != "prepared" or failed["status"] != "failed":
                raise ValueError("Fixture did not cover both routing branches")
            for plan in (p, failed):
                result = readout(s, plan, ReplayModel([{"answer": FIXTURE["hitab"]}]))
                if result["status"] != "ok":
                    raise ValueError("Fixture readout failed")
        elif phase != "plan":
            path = folder / f"answer-{i}.json"
            if phase == "score" and not path.exists():
                raise ValueError("Missing answer")
            result = checkpoint(path, digest([key, i, p]), lambda: readout(s, p, backend()))
            if phase == "score":
                verify_pair(s, p, result, teacher, qa)
                costs.append(dict(id=s["id"], fallback=p["status"] == "failed",
                                  teacher_calls=len(p["generation_trace"]),
                                  qa_calls=len(result["generation_trace"]),
                                  control_qa_calls=len(rows[i][2]["generation_trace"])))
            candidate[i] = score(s, result)
    report = dict(binding=key, phase=phase, n=len(rows), eligible=18, control=sum(control),
                  exposed_correct=sum(control[i] for i, x in enumerate(rows) if x[3]))
    if phase in ("score", "answer"):
        report.update(candidate=sum(candidate), wins=sum(b > a for a,b in zip(control, candidate)),
                      losses=sum(b < a for a,b in zip(control, candidate)))
    if phase == "score":
        report["costs"] = costs
        report["fallbacks"] = sum(x["fallback"] for x in costs)
        report["prepared"] = len(costs) - report["fallbacks"]
        report["paired"] = paired_accuracy([r[0] for r in rows], control, candidate)
        report["details"] = [dict(id=row[0]["id"], eligible=row[3], control=a, candidate=b)
                             for row,a,b in zip(rows, control, candidate, strict=True)]
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("phase", choices=["fixture", "plan", "answer", "score"])
    args = parser.parse_args()
    print(json.dumps(run(args.root, args.phase)))
