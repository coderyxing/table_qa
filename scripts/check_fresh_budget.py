"""Measure frozen first-turn prompts without loading weights or filtering examples."""
import json
from pathlib import Path

from scripts.run_fresh_validation import (
    DATASETS, PLAN_FIXTURE, FIXTURE, ReplayModel, prepare_selected, compare,
    read_jsonl, cfg, digest, verify_qa_adapter,
)


def measure(rows, policy, teacher, student):
    def count(tokenizer, messages):
        return len(tokenizer.apply_chat_template(messages, tokenize=True, add_generation_prompt=True))

    report = []
    for s in rows:
        plan = prepare_selected(s, ReplayModel([PLAN_FIXTURE]), cfg(), policy)
        ds = s["dataset"]
        answers = compare(s, plan, ReplayModel([{"answer": FIXTURE[ds]}] * 4), policy)
        direct = answers["direct"]
        if plan["status"] != "prepared" or direct["status"] != "ok":
            raise ValueError(s["id"])
        t = plan["generation_trace"][0]["messages"]
        q = direct["generation_trace"][0]["messages"]
        report.append(dict(id=s["id"], planner=count(teacher, t), direct=count(student, q),
                           planner_hash=digest(t), direct_hash=digest(q)))
    limits = dict(planner=policy["teacher_model"]["max_input_tokens"],
                  direct=policy["qa_models"][ds]["max_input_tokens"])
    summary = {k: dict(limit=v, maximum=max(r[k] for r in report),
                       overflow=sum(r[k] > v for r in report)) for k, v in limits.items()}
    return dict(summary=summary, prompts=report, samples=digest(rows))


def main():
    from transformers import AutoTokenizer
    policy = json.loads(Path("configs/retained_method_20261123.json").read_text(encoding="utf8"))
    bindings = json.loads(Path("inputs/bindings.json").read_text())
    def load(spec):
        return AutoTokenizer.from_pretrained(spec["model"], local_files_only=True)
    teacher = load(policy["teacher_model"])
    report = {}
    for ds in DATASETS:
        rows = read_jsonl(Path("inputs") / ds / "samples.jsonl")
        if digest(rows) != bindings[ds]:
            raise ValueError(ds)
        identity = verify_qa_adapter(rows[0], policy)
        report[ds] = measure(rows, policy, teacher, load(policy["qa_models"][ds]))
        report[ds]["adapter"] = identity
        print(ds, len(rows), report[ds]["summary"], flush=True)
    with Path("first-turn-budget.json").open("x", encoding="utf8") as stream:
        json.dump(report, stream, indent=2)


if __name__ == "__main__":
    main()
