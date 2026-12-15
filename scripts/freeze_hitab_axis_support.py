"""Freeze a question-anchored alternate view and a full-matrix readout on empty plans."""
import json
from pathlib import Path

from scripts.historical_controls import historical
from tableqa.core import TableState
from tableqa.data import digest
from tableqa.failure_readout import matrix_messages
from tableqa.hitab_axis_support import expanded_rows
from tableqa.hitab_pipeline import qa_messages
from tableqa.inference import public
from tableqa.row_abstracts import source_rows


BINDING = "10f8cba941b5599c49153075ba45ab049b50295ea9012ec1b0191bd9f92f2ddd"


def clean(sample):
    return dict(public(sample), _hitab=sample["_hitab"])


def proposals(sample, plan):
    selected = expanded_rows(sample, plan)
    if selected is None:
        return None
    rows, witness = selected
    all_rows = source_rows(public(sample), TableState.from_table(sample["table"]), [])
    if witness["original_rows"] or not rows:
        raise ValueError("Expected an empty original and nonempty expansion")
    return {"full_paths": qa_messages(sample, all_rows), "paths": qa_messages(sample, rows),
            "matrix": matrix_messages(sample, all_rows)}, witness


def prepare(root, tokenizer, policy):
    batches = {}
    for batch in ("development", "transfer"):
        samples, plans, _, controls, _ = historical(root, batch, "hitab", policy)
        rows = []
        for i, (s, p, old) in enumerate(zip(samples, plans, controls, strict=True)):
            proposal = proposals(clean(s), p)
            if proposal is None:
                continue
            prompts, witness = proposal
            if old["initial_messages"] != qa_messages(s, []):
                raise ValueError("Underlying QA inputs changed")
            tokens = {k: len(tokenizer.apply_chat_template(v, tokenize=True, add_generation_prompt=True))
                      for k, v in prompts.items()}
            if max(tokens.values()) > 3584 or p["metrics"]["repairs"] not in (0, 1):
                raise ValueError("Unexpected QA budget")
            rows.append(dict(index=i, id=s["id"], plan=digest(p), witness=witness, tokens=tokens,
                             prompts={k: digest(v) for k, v in prompts.items()},
                             remaining=1-p["metrics"]["repairs"]))
        batches[batch] = rows
    return dict(policy=digest(policy), batches=batches)


if __name__ == "__main__":
    from transformers import AutoTokenizer
    root = Path("runs/literature-development-20261210")
    tokenizer = AutoTokenizer.from_pretrained("runs/hitab-extension-20261117/qa-tokenizer", local_files_only=True)
    policy = json.loads(Path("configs/retained_method_20261123.json").read_bytes())
    manifest = prepare(root, tokenizer, policy)
    for batch, rows in manifest["batches"].items():
        print(batch, [(r["index"], r["tokens"], r["remaining"]) for r in rows])
    if digest(manifest) != BINDING:
        raise ValueError("Protocol drift")
    path = root / "hitab-axis-support-v1.json"
    if path.exists():
        if json.loads(path.read_bytes()) != manifest:
            raise ValueError("Changed freeze")
    else:
        with path.open("x", encoding="utf8") as f:
            json.dump(manifest, f, indent=2, ensure_ascii=False)
    print(digest(manifest))
