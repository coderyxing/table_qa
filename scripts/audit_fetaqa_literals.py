"""Offline FeTaQA reference literals. No annotation enters a prompt."""
from collections import Counter
import json
import re

from scripts.run_literature_development import study_inputs
from tableqa.data import read_jsonl,digest
from pathlib import Path
from tableqa.core import run_plan, TableState
from tableqa.fetaqa_parallel_rows import parallel_rows


def norm(value):
    return " " + " ".join(re.findall(r"\d+(?:[.,]\d+)*%?|\w+", str(value).casefold())) + " "


def kind(value):
    if re.search(r"\b(?:18|19|20)\d\d\b", value):
        return "year_or_date"
    if re.fullmatch(r"[\d,.%+-]+", value):
        return "numeric"
    if len(re.findall(r"\b[A-Z][a-z]+", value)) >= 2:
        return "capitalized_phrase"
    return "other"


def audit(d, transfer):
    samples, plans, _ = study_inputs(d / "inputs", "fetaqa")
    base = d if transfer else d / "verified-download"
    preds = read_jsonl(base / "gpu-fetaqa/predictions.jsonl")
    counts, outcomes = Counter(), Counter()
    for s, p, record in zip(samples, plans, preds, strict=True):
        a = record["baseline"]
        if s["id"] != a["id"] or digest(p) != a["common_preparation_hash"]:
            raise ValueError("Unbound prediction")
        counts[a["status"]] += 1
        if a["status"] != "ok":
            continue
        msg = a["initial_messages"]
        if a["generation_trace"][0]["messages"] != msg:
            raise ValueError("Unexpected prompt")
        payload = json.loads(msg[1]["content"])
        ev = payload["evidence"]
        visible = [norm(v) for row in ev["rows"] for v in row["values"]]
        visible.extend(norm(c["header"]) for c in ev["columns"])
        known = [norm(s["question"]), norm(s["title"])]
        matrix = [s["table"]["headers"], *s["table"]["rows"]]
        values, origins = {}, {}
        for r, c in s["highlighted_cells"]:
            if not (0 <= r < len(matrix) and 0 <= c < len(matrix[r])):
                raise ValueError("Bad coordinate")
            raw = str(matrix[r][c]).strip()
            key = norm(raw)
            if key.strip() and key in norm(s["reference"]) and not any(key in t for t in known):
                values[key] = kind(raw)
                origins.setdefault(key, set()).add(f"r{r-1}" if r else "header")
        state, steps = run_plan(TableState.from_table(s["table"]), p["operations"])
        if state.row_ids != [r["row_id"] for r in ev["rows"]]:
            raise ValueError("Evidence mismatch")
        alt = parallel_rows(s["table"],p["operations"])
        if alt:
            counts["trigger"]+=1
            counts["extra_rows"]+=len(alt["rows"])
        for key, category in values.items():
            shown = any(key in t for t in visible)
            repeated = key in norm(a["answer"])
            outcomes[category, shown, repeated] += 1
            if not shown:
                if alt and origins[key].intersection(alt["rows"]):
                    counts["restored_source"]+=1
                ids = {row["row_id"] for row in ev["rows"]}
                if not ids & origins[key] and "header" not in origins[key]:
                    step = next(t for t in steps if not origins[key].intersection(t["after"]["row_ids"]))
                    op = step["operation"]
                    counts[(op["op"],op.get("cmp"),bool(step["after"]["row_ids"]))] += 1
                counts["source_row_present" if ids & origins[key] else "header" if "header" in origins[key] else "source_row_absent"] += 1
    return counts, outcomes


if __name__ == "__main__":
    root = Path("runs/literature-development-20261210")
    for transfer in (False, True):
        print(audit(root / "transfer-retained" if transfer else root, transfer))
