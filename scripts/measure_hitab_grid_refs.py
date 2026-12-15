"""Compare development prompt lengths only. Never access labels to select a format."""
import argparse
import json
from pathlib import Path

from scripts.run_fresh_validation import PLAN_FIXTURE, ReplayModel, cfg, digest, prepare_selected, read_jsonl
from tableqa.hitab_grid_refs import encode_prompt, encode_runs


def measure(samples, policy, tokenizer):
    rows = []
    for sample in samples:
        if sample["dataset"] != "hitab" or sample["split"] != "validation":
            raise ValueError("Expected HiTab development records")
        plan = prepare_selected(sample, ReplayModel([PLAN_FIXTURE]), cfg(), policy)
        initial = plan["generation_trace"][0]["messages"]
        prompts = dict(original=initial, references=encode_prompt(initial), runs=encode_runs(initial))
        lengths = {key: len(tokenizer.apply_chat_template(value, tokenize=True, add_generation_prompt=True))
                   for key, value in prompts.items()}
        rows.append(dict(id=sample["id"], lengths=lengths, prompt_hashes={k:digest(v) for k,v in prompts.items()}))
    limit = policy["teacher_model"]["max_input_tokens"]
    summary = {}
    for name in ("original", "references", "runs"):
        sizes = [r["lengths"][name] for r in rows]
        summary[name] = dict(total=sum(sizes), maximum=max(sizes), overflow=sum(x > limit for x in sizes))
    return dict(samples=digest(samples), policy=digest(policy), limit=limit, summary=summary, rows=rows)


if __name__ == "__main__":
    from transformers import AutoTokenizer
    parser = argparse.ArgumentParser()
    parser.add_argument("samples", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    policy = json.loads(Path("configs/retained_method_20261123.json").read_text(encoding="utf8"))
    tok = AutoTokenizer.from_pretrained(policy["teacher_model"]["model"], local_files_only=True)
    report = measure(read_jsonl(args.samples), policy, tok)
    with args.output.open("x", encoding="utf8") as f:
        json.dump(report, f, indent=2)
    print(report["summary"])
