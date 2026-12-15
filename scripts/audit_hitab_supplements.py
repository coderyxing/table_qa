from collections import Counter
from pathlib import Path

from scripts.run_literature_development import study_inputs
from tableqa.data import digest, read_jsonl
from tableqa.hitab_literal_paths import supplement
from tableqa.hitab_diagnostics import evidence_coverage


def audit(root, tokenizer):
    def count(messages):
        return len(tokenizer.apply_chat_template(messages, tokenize=True, add_generation_prompt=True))

    for name, d in (("development", root), ("transfer", root/"transfer-retained")):
        samples, plans, _ = study_inputs(d/"inputs", "hitab")
        old = read_jsonl((d/"verified-download" if d == root else d)/"gpu-hitab/predictions.jsonl")
        counts = Counter()
        for sample, plan, rec in zip(samples, plans, old, strict=True):
            pred = rec["baseline"]
            if pred["common_preparation_hash"] != digest(plan) or pred["id"] != sample["id"]:
                raise ValueError("Plan mismatch")
            clean = {k: sample[k] for k in ("id","dataset","table","_hitab","question","title","task")}
            by_mode = {}
            for mode in ("rows", "columns", "both"):
                result = supplement(clean, plan, count, mode=mode)
                if result is None:
                    continue
                if supplement(clean, plan, count, mode=mode, limit=result["tokens"] - 1) is not None:
                    raise ValueError("Oversized prompt was not rejected")
                by_mode[mode] = set(result["added"])
                base = pred["initial_messages"]
                messages = result["messages"]
                prefix = base[1]["content"] + "\nAdditional source view:\n"
                if not messages[1]["content"].startswith(prefix) or not messages[0]["content"].startswith(base[0]["content"]):
                    raise ValueError("Original evidence changed")
                extra = [messages[0], dict(content=messages[1]["content"][len(prefix):])]
                before = evidence_coverage(sample, plan, base)
                side = evidence_coverage(sample, plan, extra)
                missing = set(before["missing_directly_visible"])
                restored = missing & set(side["directly_visible"])
                counts[mode, "trigger"] += 1
                counts[mode, "max_tokens"] = max(counts[mode, "max_tokens"], result["tokens"])
                counts[mode, "new_full_coverage"] += int(bool(missing) and missing == restored)
            rows, cols = by_mode.get("rows", set()), by_mode.get("columns", set())
            if rows & cols or by_mode.get("both", set()) != rows | cols:
                raise ValueError("Unexpected overlap or budget truncation in historical pilot")
        print(name, counts)


if __name__ == "__main__":
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained("runs/hitab-extension-20261117/qa-tokenizer", local_files_only=True)
    audit(Path("runs/literature-development-20261210"), tok)
