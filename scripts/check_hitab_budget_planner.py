"""Replay frozen prompt lengths to check routing and shared repair on development tables."""
from collections import Counter
import json
from pathlib import Path

from scripts.run_fresh_validation import PLAN_FIXTURE, ReplayModel, cfg, prepare_selected
from tableqa.data import digest, read_jsonl
from tableqa.hitab_budget_planner import prepare
from tableqa.hitab_grid_refs import unpack_runs
from tableqa.hitab_serialization import dump
from tableqa.models import ContextLimitError


class MeasuredLengths:
    def __init__(self, row):
        self.lengths = {key: row["lengths"][arm] for arm,key in row["prompt_hashes"].items()}

    def apply_chat_template(self, messages, **kwargs):
        return range(self.lengths[digest(messages)])


class Fixture(ReplayModel):
    def __init__(self, lengths):
        super().__init__([PLAN_FIXTURE])
        self.lengths = lengths

    def generate(self, messages):
        size = len(self.lengths.apply_chat_template(messages))
        if size > 3584:
            raise ContextLimitError(size, 3584)
        return super().generate(messages)


def audit(root):
    samples = read_jsonl(root / "inputs/hitab/samples.jsonl")
    timings = json.loads((root / "hitab-run-lengths-v1.json").read_bytes())
    policy = json.loads(Path("configs/retained_method_20261123.json").read_text(encoding="utf8"))
    if (digest(samples) != timings["samples"] or digest(policy) != timings["policy"]
            or timings["limit"] != 3584):
        raise ValueError("Input identity changed")
    counts = Counter()
    for sample, row in zip(samples, timings["rows"], strict=True):
        lengths = MeasuredLengths(row)
        baseline = prepare_selected(sample, ReplayModel([PLAN_FIXTURE]), cfg(), policy)
        expected = baseline["generation_trace"][0]["messages"]
        result = prepare(sample, Fixture(lengths), cfg(), lengths)
        decision = result["first_turn"]
        route = decision["route"]
        counts[route] += 1
        if sample["id"] != row["id"] or result["metrics"]["model_calls"] != 1:
            raise ValueError("Unexpected first-turn identity or cost")
        messages = result["generation_trace"][0]["messages"]
        if route == "runs":
            if unpack_runs(json.loads(messages[1]["content"])) != json.loads(expected[1]["content"]):
                raise ValueError("Prompt reconstruction failed")
            repaired = prepare(sample, ReplayModel([{}, PLAN_FIXTURE]), cfg(), lengths)
            trace = repaired["generation_trace"]
            retry = trace[1]["messages"][1]["content"]
            payload = json.loads(retry)
            if retry != dump(payload):
                raise ValueError("Repair expanded grid whitespace")
            payload.pop("repair_feedback")
            if payload != json.loads(messages[1]["content"]):
                raise ValueError("Repair changed the compressed evidence")
            if (repaired["status"] != "prepared" or repaired["metrics"]["repairs"] != 1
                    or len(trace) != 2 or "repair_feedback" not in json.loads(trace[1]["messages"][1]["content"])):
                raise ValueError("Repair protocol changed")
        elif messages != expected:
            raise ValueError("Changed non-triggered prompt")
        if route == "both_overflow":
            if result["failure"]["type"] != "ContextLimitError":
                raise ValueError("Expected untouched overflow")
        elif result["status"] != "prepared" or result["operations"] != baseline["operations"]:
            raise ValueError("Fixture execution mismatch")
    return counts


if __name__ == "__main__":
    print(audit(Path("runs/literature-development-20261210")))
