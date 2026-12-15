"""Offline coordinate audit for public header supports. No predictions or training targets."""
from collections import Counter
from pathlib import Path
import json
import re

from scripts.freeze_hitab_axis_support import clean, prepare, BINDING
from scripts.historical_controls import historical
from tableqa.data import digest, read_jsonl
from tableqa.hitab_axis_support import expanded_rows, propose
from tableqa.hitab_diagnostics import evidence_coverage
from tableqa.hitab_pipeline import qa_messages


def training(root):
    counts = Counter()
    sources = read_jsonl(root / "sources.jsonl")
    records = read_jsonl(root / "records.jsonl")
    if len(sources) != 4096:
        raise ValueError("Incomplete training pool")
    for s, record in zip(sources, records, strict=True):
        if s["split"] != "train" or record["source_sample_hash"] != digest(s):
            raise ValueError("Unexpected source")
        found = propose(s["question"], s["table"], s["_hitab"])
        supervision = s["_supervision"]
        formulas = supervision["answer_formulas"]
        if not formulas or len(formulas) != 1 or not re.fullmatch(r"=[A-Z]+[1-9][0-9]*", str(formulas[0])):
            counts["other_formula"] += 1
            continue
        mapping = supervision["reference_cells_map"][formulas[0][1:]]
        match = re.fullmatch(r"\(\s*(\d+)\s*,\s*(\d+)\s*\)", mapping)
        if not match:
            raise ValueError("Invalid mapping")
        row, col = map(int, match.groups())
        counts["single"] += 1
        hits = []
        for axis, target in (("left", f"r{row}"), ("top", f"c{col}")):
            ids = found[axis]["ids"] if found[axis] else []
            if len(ids) == 1:
                counts[axis + "_one"] += 1
                counts[axis + "_correct"] += int(ids[0] == target)
                hits.append(ids[0] == target)
        if len(hits) == 2:
            counts["both_one"] += 1
            counts["both_correct"] += int(all(hits))
    return dict(sources=digest(sources), counts=dict(counts))


def audit(root, tokenizer, policy):
    manifest = prepare(root, tokenizer, policy)
    if digest(manifest) != BINDING:
        raise ValueError("Changed historical triggers")
    report = {}
    for batch, specs in manifest["batches"].items():
        samples, plans, _, controls, _ = historical(root, batch, "hitab", policy)
        stats = Counter()
        eligible = []
        for i, (s, p, old) in enumerate(zip(samples, plans, controls, strict=True)):
            result = expanded_rows(clean(s), p, empty_only=False)
            if not result:
                continue
            rows, witness = result
            msg = qa_messages(clean(s), rows)
            before = evidence_coverage(s, p, old["initial_messages"])
            after = evidence_coverage(s, p, msg)
            if set(before["directly_visible"]) - set(after["directly_visible"]):
                raise ValueError("Lost reference coordinates")
            token_count = len(tokenizer.apply_chat_template(msg, tokenize=True, add_generation_prompt=True))
            if token_count > 3584:
                raise ValueError("Unbudgeted proposal")
            group = "nonempty" if witness["original_rows"] else "empty"
            if group == "empty":
                eligible.append(i)
            stats[group + "_triggers"] += 1
            if before["all_references_directly_visible"]:
                stats[group + "_already"] += 1
            elif after["all_references_directly_visible"]:
                stats[group + "_restored"] += 1
            else:
                stats[group + "_unresolved"] += 1
        if eligible != [s["index"] for s in specs]:
            raise ValueError("Routing drift")
        report[batch] = dict(counts=dict(stats), input_tokens={
            arm: sum(spec["tokens"][arm] for spec in specs) for arm in ("paths", "full_paths", "matrix")
        })
    return report


if __name__ == "__main__":
    from transformers import AutoTokenizer
    root = Path("runs/literature-development-20261210")
    tokenizer = AutoTokenizer.from_pretrained("runs/hitab-extension-20261117/qa-tokenizer", local_files_only=True)
    config = json.loads(Path("configs/retained_method_20261123.json").read_bytes())
    print(json.dumps(dict(training=training(Path("runs/hitab-qa-scale-4096-candidate-20261123")),
                          historical=audit(root, tokenizer, config)), indent=2))
