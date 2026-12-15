"""Optional separate evidence for empty HiTab conjunctions. No gold inputs."""
import re

from .core import TableState, run_plan
from .hitab import axis_paths, restore_table
from .hitab_left_paths import select_left_paths


def match_groups(paths, filters):
    groups = set()
    for path in paths:
        cells = []
        for op in filters:
            literal = op["value"].strip().casefold()
            hits = []
            for node in path:
                if node["cell"].split(":")[1] != op["column"]:
                    continue
                value = str(node["value"]).strip().casefold()
                if (value == literal if op["cmp"] == "eq" else
                        re.search(r"(?<!\w)" + re.escape(literal) + r"(?!\w)", value)):
                    hits.append(node["cell"])
            if len(hits) != 1:
                break
            cells.append(hits[0])
        if len(cells) == len(filters) and len(set(cells)) >= 2:
            groups.add(tuple(sorted(set(cells))))
    return [list(group) for group in sorted(groups)]


def alternate(sample, plan):
    if sample["dataset"] != "hitab" or plan["status"] != "prepared" or plan["id"] != sample["id"]:
        return None
    ops = plan["operations"]
    if not ops or ops[-1]["op"] != "abstract" or any(
            op["op"] not in {"project", "filter"} for op in ops[:-1]):
        return None
    filters = [op for op in ops if op["op"] == "filter"]
    if len(filters) < 2 or any(
            op.get("type") != "text" or op.get("cmp") not in {"eq", "contains"}
            or not isinstance(op.get("value"), str) or not op["value"].strip()
            or "numeric_view" in op for op in filters):
        return None
    state = TableState.from_table(sample["table"])
    original, _ = run_plan(state, ops)
    if original.row_ids:
        return None
    raw = restore_table(sample["table"], sample["_hitab"])
    groups = match_groups(axis_paths(raw["left_root"], raw["texts"]), filters)
    if not groups:
        return None
    selected, witness = select_left_paths(sample, state, groups)
    if not selected.row_ids:
        return None
    # Parent rows are context, never additional matches for a count.
    anchors = {cell.split(":")[0] for group in groups for cell in group}
    witness["context_only"] = [r for r in state.row_ids if r in anchors and r not in selected.row_ids]
    return selected, witness


def paired_messages(sample, plan):
    """Build two fixed-plan QA prompts, keeping ancestor roles explicit."""
    from .hitab_pipeline import qa_messages
    from .inference import public
    from .row_abstracts import source_rows

    branch = alternate(sample, plan)
    if branch is None:
        return None
    selected, witness = branch
    hits = set(selected.row_ids)
    context = set(witness["context_only"])
    raw = source_rows(public(sample), TableState.from_table(sample["table"]), [])
    prompts = {}
    for arm, extra in (("matched", set()), ("context", context)):
        rows = [r for r in raw if r["row_id"] in hits | extra]
        messages = qa_messages(sample, rows)
        messages[0]["content"] += (
            "\nRows matched by the left header path: " + ", ".join(selected.row_ids)
            + ". Other rows provide context only. Do not count them as additional matches.")
        prompts[arm] = messages
    return prompts, witness
