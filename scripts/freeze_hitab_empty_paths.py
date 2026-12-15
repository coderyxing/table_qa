"""CPU preflight of two path readouts on historical HiTab questions."""
import hashlib
import json
from pathlib import Path

from scripts.run_literature_development import study_inputs
from tableqa.data import digest, read_jsonl
from tableqa.hitab_empty_path import paired_messages
from tableqa.hitab_evaluation import OfficialHiTabScorer
from tableqa.hitab_pipeline import qa_messages
from tableqa.representation import restored_rows


def freeze(root, tokenizer):
    scorer = OfficialHiTabScorer(root / "inputs/hitab/official")
    batches = {}
    for name, folder in (("development", root), ("transfer", root / "transfer-retained")):
        samples, plans, _ = study_inputs(folder / "inputs", "hitab")
        saved = folder / "verified-download" if name == "development" else folder
        previous = read_jsonl(saved / "gpu-hitab/predictions.jsonl")
        rows = []
        if len(samples) != 100:
            raise ValueError("Incomplete historical batch")
        for i, (s, p, record) in enumerate(zip(samples, plans, previous, strict=True)):
            old = record["baseline"]
            if (s["split"] != "validation" or s["id"] != old["id"] or p["id"] != s["id"]
                    or old["common_preparation_hash"] != digest(p)):
                raise ValueError("Parent mismatch")
            clean = {k: s[k] for k in ("id", "dataset", "question", "title", "task", "table", "_hitab")}
            branch = paired_messages(clean, p)
            if not branch:
                continue
            prompts, witness = branch
            if (restored_rows(s, p) or old["initial_messages"] != qa_messages(s, [])
                    or prompts["matched"] == prompts["context"] or not witness["context_only"]):
                raise ValueError("Invalid control or ineffective treatment")
            sizes = {arm: len(tokenizer.apply_chat_template(messages, tokenize=True,
                     add_generation_prompt=True)) for arm, messages in prompts.items()}
            repairs = p["metrics"]["repairs"]
            if max(sizes.values()) > 3584 or repairs not in (0, 1):
                raise ValueError("Protocol budget exceeded")
            rows.append(dict(index=i, id=s["id"], plan=digest(p), witness=digest(witness),
                             prompts={k: digest(v) for k, v in prompts.items()}, tokens=sizes,
                             remaining_repairs=1-repairs, control=digest(old),
                             correct=scorer.score(old["answer"], s["reference"], status=old["status"])))
        if len(rows) != 5:
            raise ValueError("Changed trigger count")
        batches[name] = dict(parent=digest([samples, plans, previous]), rows=rows)
    return batches


if __name__ == "__main__":
    from transformers import AutoTokenizer
    cache = Path("runs/hitab-extension-20261117/qa-tokenizer")
    verification = json.loads((cache / "verification.json").read_bytes())
    for filename, info in verification["files"].items():
        if hashlib.sha256((cache / filename).read_bytes()).hexdigest() != info["sha256"]:
            raise ValueError("Tokenizer changed")
    root = Path("runs/literature-development-20261210")
    manifest = freeze(root, AutoTokenizer.from_pretrained(cache, local_files_only=True))
    manifest["tokenizer"] = digest(verification)
    path = root / "hitab-empty-paths-v1.json"
    if path.exists():
        if manifest != json.loads(path.read_bytes()):
            raise ValueError("Frozen pilot changed")
    else:
        with path.open("x", encoding="utf8") as handle:
            json.dump(manifest, handle, indent=2)
    print(digest(manifest))
