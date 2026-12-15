"""Replay first calls only. Never score old second responses against changed messages."""
from collections import Counter
from pathlib import Path
import json

from scripts.run_fresh_validation import cfg, ReplayModel, PLAN_FIXTURE, prepare_selected
from tableqa.data import read_jsonl, digest
from tableqa.numeric_feedback import prepare


def audit(samples, plans, prompts=None, *, distinguish_operands=False):
    policy = json.loads(Path("configs/retained_method_20261123.json").read_text(encoding="utf8"))
    rows = []
    for sample, plan in zip(samples, plans, strict=True):
        if sample["id"] != plan["id"] or sample["dataset"] != plan["dataset"]:
            raise ValueError("Mismatched input")
        if not plan["metrics"]["repairs"]:
            continue
        first, retry = plan["generation_trace"][:2]
        if first["accepted"] or not first["response"]:
            raise ValueError("Unexpected initial call")
        model = ReplayModel([first["response"]["text"], PLAN_FIXTURE])
        result = prepare(sample, model, cfg(), distinguish_operands=distinguish_operands)
        start, end = result["generation_trace"]
        base = prepare_selected(sample, ReplayModel([first["response"]["text"], PLAN_FIXTURE]), cfg(), policy)
        baseline, control = base["generation_trace"]
        numeric = first["error"].startswith("Ambiguous numeric value:")
        if (start["messages"] != baseline["messages"] or (numeric and start["error"] != first["error"])
                or start["messages"][1] != first["messages"][1] or start["error"] != baseline["error"]):
            raise ValueError(f"First call changed: {sample['id']}")
        old = json.loads(control["messages"][1]["content"])
        new = json.loads(end["messages"][1]["content"])
        a, b = old.pop("repair_feedback"), new.pop("repair_feedback")
        if (old != new or control["messages"][0] != end["messages"][0]
                or result["metrics"]["repairs"] != 1 or result["status"] != "prepared"):
            raise ValueError("Evidence, repair budget or fixture changed")
        changed = a != b
        compact_plan = prepare(sample, ReplayModel([first["response"]["text"], PLAN_FIXTURE]),
                               cfg(), compact=True, distinguish_operands=distinguish_operands)
        compact_messages = compact_plan["generation_trace"][1]["messages"]
        if (compact_messages[0] != end["messages"][0]
                or json.loads(compact_messages[1]["content"]) != json.loads(end["messages"][1]["content"])
                or (not changed and compact_messages != end["messages"])):
            raise ValueError("Changed feedback semantics or nonnumeric formatting")
        if prompts is not None:
            prompts.append(dict(id=sample["id"], before=control["messages"], after=end["messages"]))
        if changed and (not numeric or "block_step" not in b):
            raise ValueError("Unexpected feedback alteration")
        rows.append(dict(id=sample["id"], numeric=numeric, changed=changed,
                         context={k:b[k] for k in ("block_step","action","column","form","invalid_operand") if k in b},
                         historical_system_match=first["messages"][0] == start["messages"][0],
                         historical_error_match=start["error"] == first["error"],
                         before=digest(control["messages"]), after=digest(end["messages"]),
                         compact=digest(compact_messages)))
    return rows


if __name__ == "__main__":
    root = Path("runs/literature-development-20261210")
    reports = {}
    for name in ("wikitq","hitab","tabfact","fetaqa","wikitq_dev"):
        dev = name.endswith("_dev")
        ds = name.split("_")[0]
        folder = (root if dev else root/"transfer-retained")/"inputs"/ds
        samples = read_jsonl(folder/"samples.jsonl")
        plans = ([r["baseline"] for r in read_jsonl(root/"wiki-retry-20261211/verified-download/result/teacher-plans.jsonl")]
                 if dev else read_jsonl(folder/"preparations.jsonl"))
        rows = audit(samples, plans)
        reports[name] = rows
        print(name, len(rows), sum(r["numeric"] for r in rows), sum(r["changed"] for r in rows),
              Counter(r["context"].get("form") for r in rows if r["numeric"]))
    with (root/"numeric-feedback-replay-v3.json").open("x", encoding="utf8") as f:
        json.dump(reports,f,indent=2)
