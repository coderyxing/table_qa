"""Measure teacher retry prompts on CPU. Input is limited to public prompt pairs."""
import argparse
import gzip
import json
from copy import deepcopy
from pathlib import Path
from statistics import median

from tableqa.data import digest, read_jsonl
from tableqa.hitab_serialization import dump


def export(root, destination, *, operands=False):
    from scripts.check_numeric_feedback import audit
    pairs = {}
    saved = json.loads((root/"numeric-feedback-replay-v3.json").read_bytes())
    for name, expected in saved.items():
        ds = name.split("_")[0]
        dev = name.endswith("_dev")
        folder = (root if dev else root/"transfer-retained")/"inputs"/ds
        plans = ([r["baseline"] for r in read_jsonl(root/"wiki-retry-20261211/verified-download/result/teacher-plans.jsonl")]
                 if dev else read_jsonl(folder/"preparations.jsonl"))
        pairs[name] = []
        if audit(read_jsonl(folder/"samples.jsonl"), plans, pairs[name]) != expected:
            raise ValueError("Frozen replay mismatch")
        if operands:
            revised = []
            rows = audit(read_jsonl(folder/"samples.jsonl"), plans, revised, distinguish_operands=True)
            for old, new in zip(expected, rows, strict=True):
                if old["before"] != new["before"] or old["id"] != new["id"]:
                    raise ValueError("Unmatched control")
                if old != new and new["context"].get("invalid_operand") != "filter_literal":
                    raise ValueError("Unexpected change outside filter literals")
                if old != new:
                    print(name, new["id"], new["context"])
            pairs[name] = revised
    with gzip.open(destination, "xt", encoding="utf8") as f:
        json.dump(pairs, f, ensure_ascii=False)


def measure(source, output):
    from transformers import AutoTokenizer
    policy = json.loads(Path("configs/retained_method_20261123.json").read_bytes())["teacher_model"]
    tokenizer = AutoTokenizer.from_pretrained(policy["model"], local_files_only=True)
    limit = policy["max_input_tokens"]
    with gzip.open(source, "rt", encoding="utf8") as f:
        pairs = json.load(f)
    report = {}
    for ds, rows in pairs.items():
        details = []
        for row in rows:
            sizes = {k:len(tokenizer.apply_chat_template(row[k], tokenize=True, add_generation_prompt=True))
                     for k in ("before","after")}
            details.append(dict(id=row["id"], sizes=sizes, before=digest(row["before"]), after=digest(row["after"])))
            if row["before"] != row["after"]:
                compact = deepcopy(row["after"])
                compact[1]["content"] = dump(json.loads(compact[1]["content"]))
                details[-1].update(compact=digest(compact), compact_size=len(
                    tokenizer.apply_chat_template(compact, tokenize=True, add_generation_prompt=True)))
        changed = [r["sizes"] for r in details if r["before"] != r["after"]]
        summary = dict(n=len(changed), before_over=sum(r["before"]>limit for r in changed),
                       after_over=sum(r["after"]>limit for r in changed),
                       new_over=sum(r["before"]<=limit<r["after"] for r in changed),
                       longest=max(r["after"] for r in changed),
                       median_added=median(r["after"]-r["before"] for r in changed))
        report[ds] = dict(summary=summary, details=details)
        print(ds, summary)
    with output.open("x",encoding="utf8") as f:
        json.dump(dict(policy=digest(policy),limit=limit,report=report),f,indent=2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action",choices=["export","export-operands","measure"])
    parser.add_argument("source",type=Path)
    parser.add_argument("destination",type=Path)
    args = parser.parse_args()
    if args.action == "measure":
        measure(args.source, args.destination)
    else:
        export(args.source, args.destination, operands=args.action == "export-operands")
