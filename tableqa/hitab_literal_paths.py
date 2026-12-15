"""Resolve multiple independent question spans on one unambiguous left path."""
import re

from .hitab import axis_paths, restore_table
from .hitab_left_nodes import select_left_nodes
from .core import TableState


def anchors(question, paths):
    text = " ".join(question.casefold().split())
    names = {}
    for path in paths:
        for node in path:
            label = " ".join(str(node["value"]).casefold().split())
            if sum(c.isalpha() for c in label) >= 3 or re.fullmatch(r"(?:19|20)\d{2}", label):
                names[node["cell"]] = label
    spans = {}
    for label in set(names.values()):
        for match in re.finditer(r"(?<!\w)" + re.escape(label) + r"(?!\w)", text):
            spans[match.span()] = label
    outer = sorted((a, b) for a, b in spans if not any(
        i <= a and b <= j and (i, j) != (a, b) for i, j in spans))
    if any(b > c for (_, b), (c, _) in zip(outer, outer[1:])):
        return None
    terms = {spans[key] for key in outer}
    if not 2 <= len(terms) <= 4:
        return None
    groups = set()
    for path in paths:
        cells = tuple(n["cell"] for n in path if names.get(n["cell"]) in terms)
        if {names[c] for c in cells} == terms:
            if len(cells) != len(terms):
                return None
            groups.add(cells)
    return list(groups.pop()) if len(groups) == 1 else None


def locate(question, table, metadata):
    raw = restore_table(table, metadata)
    nodes = anchors(question, axis_paths(raw["left_root"], raw["texts"]))
    if not nodes:
        return None
    sample = dict(dataset="hitab", table=table, _hitab=metadata)
    state, witness = select_left_nodes(sample, TableState.from_table(table), nodes)
    if not state.row_ids:
        return None
    parents = {n.split(":")[0] for n in nodes} - set(state.row_ids)
    return dict(matched=state.row_ids, context=sorted(parents, key=lambda r: int(r[1:])),
                witness=witness)


def supplement(sample, plan, count, *, mode, limit=3584):
    """Keep original QA evidence intact and add a separate, bounded source view."""
    from .hitab_pipeline import qa_messages
    from .inference import public
    from .representation import restored_rows
    from .row_abstracts import source_rows

    if mode not in ("rows", "columns", "both"):
        raise ValueError("Unknown supplemental view")
    if sample["dataset"] != "hitab" or sample["id"] != plan["id"]:
        raise ValueError("Unbound HiTab plan")
    if plan["status"] != "prepared":
        return None
    found = locate(sample["question"], sample["table"], sample["_hitab"])
    if not found:
        return None
    old = restored_rows(sample, plan)
    present = {r["row_id"] for r in old}
    if any(not re.fullmatch(r"r\d+", rid) for rid in present):
        return None
    original = qa_messages(sample, old)
    requested = set(found["matched"])
    if mode == "rows":
        requested -= present
    elif mode == "columns":
        requested &= present
    width = sample["_hitab"]["raw_width"]
    complete = {r["row_id"] for r in old if
                {f"c{i}" for i in range(width)} <= {f["column"] for f in r["fields"]}}
    requested -= complete
    if not requested:
        return None
    raw = source_rows(public(sample), TableState.from_table(sample["table"]), [])
    extra = [r for r in raw if r["row_id"] in requested]
    view = qa_messages(sample, extra)
    messages = [dict(m) for m in original]
    messages[0]["content"] += (
        "\nAdditional source rows below match the question's left header path. "
        "The empty flag applies only to the first view. Shared row IDs refer to the same record. "
        "Do not add these rows to counts or aggregates.")
    messages[1]["content"] += "\nAdditional source view:\n" + view[1]["content"]
    tokens = count(messages)
    if tokens > limit:
        return None
    return dict(messages=messages, tokens=tokens, added=[r["row_id"] for r in extra],
                witness=found["witness"])
