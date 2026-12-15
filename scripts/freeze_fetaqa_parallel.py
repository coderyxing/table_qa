"""Freeze FeTaQA branch-only readout against complete historical batches."""
import json
from pathlib import Path
from scripts.run_literature_development import study_inputs
from scripts.run_fresh_validation import cfg, ReplayModel, FIXTURE
from tableqa.accuracy_repair import answer, qa_messages, repair_feedback
from tableqa.core import TableState
from tableqa.data import digest, read_jsonl
from tableqa.fetaqa_parallel_rows import parallel_rows
from tableqa.inference import public
from tableqa.representation import answer_arm
from tableqa.row_abstracts import source_rows


def readout(sample, plan, branch, model):
    def build(s, old, arm):
        if old:
            raise ValueError("Expected empty original")
        rows = source_rows(s, TableState.from_table(s["table"]), [])
        selected = [row for row in rows if row["row_id"] in branch["rows"]]
        return qa_messages(s, selected, arm)
    result = answer_arm(sample, plan, {}, "table", model, cfg(),
                        message_builder=build, feedback_builder=repair_feedback)
    result.update(study="fetaqa-parallel-readout-v1", branch=branch)
    return result


def freeze(root, tokenizer):
    batches = {}
    for name, d in (("development", root), ("transfer", root/"transfer-retained")):
        samples, plans, _ = study_inputs(d/"inputs", "fetaqa")
        folder = d/"verified-download" if d == root else d
        preds = read_jsonl(folder/"gpu-fetaqa/predictions.jsonl")
        cases = []
        if len(samples) != 100:
            raise ValueError("Incomplete batch")
        for i, (s, p, z) in enumerate(zip(samples, plans, preds, strict=True)):
            old = z["baseline"]
            if old["id"] != s["id"] or old["common_preparation_hash"] != digest(p):
                raise ValueError("Changed parent")
            if p["status"] != "prepared":
                continue
            branch = parallel_rows(s["table"], p["operations"])
            if branch is None:
                continue
            good = {"answer": FIXTURE["fetaqa"]}
            control = answer(s, p, ReplayModel([good]), cfg(), "R2")
            if control["initial_messages"] != old["initial_messages"]:
                raise ValueError("Changed control prompt")
            remaining = cfg().max_repairs - p["metrics"]["repairs"]
            for failures in range(remaining + 1):
                out = readout(public(s), p, branch, ReplayModel([{}]*failures + [good]))
                if out["status"] != "ok" or len(out["generation_trace"]) != failures + 1:
                    raise ValueError("Unexpected fixture failure")
            messages = out["initial_messages"]
            before, after = [json.loads(m[1]["content"]) for m in (old["initial_messages"], messages)]
            before.pop("evidence")
            ev = after.pop("evidence")
            if not before.pop("empty_result") or after.pop("empty_result") or before != after:
                raise ValueError("Changed question or empty flag")
            expected = [dict(row_id=r, values=s["table"]["rows"][int(r[1:])]) for r in branch["rows"]]
            if ev["rows"] != expected:
                raise ValueError("Source mismatch")
            tokens = len(tokenizer.apply_chat_template(messages, tokenize=True, add_generation_prompt=True))
            if tokens > 3584 or messages[0] != control["initial_messages"][0]:
                raise ValueError("Budget or instruction drift")
            cases.append(dict(index=i, id=s["id"], branch=branch, plan=digest(p),
                              tokens=tokens, prompt=digest(messages), remaining=remaining))
        batches[name] = dict(parent=digest([samples, plans, preds]), cases=cases)
    return batches


if __name__ == "__main__":
    from transformers import AutoTokenizer
    root = Path("runs/literature-development-20261210")
    tok = AutoTokenizer.from_pretrained("runs/hitab-extension-20261117/qa-tokenizer", local_files_only=True)
    data = freeze(root, tok)
    for batch in data.values():
        print([(r["index"], r["tokens"], r["remaining"]) for r in batch["cases"]])
    print(digest(data))

    target = root / "fetaqa-parallel-v1.json"
    if target.exists():
        if json.loads(target.read_bytes()) != data:
            raise ValueError("Existing freeze differs")
    else:
        with target.open("x", encoding="utf8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
