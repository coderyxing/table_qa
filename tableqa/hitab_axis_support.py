"""Coordinate candidates from question terms that distinguish source header paths.

This read-only proposal neither executes an answer nor changes the current chain.
All coordinates refer to original cells; no aliases are counted as observations.
"""
from collections import defaultdict
import re
import unicodedata

from .hitab import axis_paths, restore_table


_IGNORE = frozenset("""
what which who whom the when where how was were have has had and are for that
from with this their than between into after before over under did all per
percentage percent number many much most more less highest lowest total average
year years point points its does these those such among there other only both
""".split())


def terms(text):
    if text is None or isinstance(text, bool):
        return set()
    text = unicodedata.normalize("NFKC", str(text)).casefold()
    return {word for word in re.findall(r"[^\W_]+", text)
            if word not in _IGNORE and ((len(word) >= 3 and word.isalpha())
                                       or re.fullmatch(r"(?:18|19|20)\d{2}", word))}


def support(paths, question_terms, axis):
    """Intersect matching path IDs before mapping to rows/columns, even with ties."""
    if axis not in ("left", "top"):
        raise ValueError("Expected left or top")
    pos = 0 if axis == "left" else 1
    index = defaultdict(set)
    coordinates = []
    anchors = {}
    for i, path in enumerate(paths):
        coordinates.append(path[-1]["cell"].split(":")[pos])
        for node in path:
            cell = node["cell"]
            if cell not in anchors:
                anchors[cell] = terms(node["value"]) & question_terms
            for word in anchors[cell]:
                index[word].add(i)
    # At least one word must distinguish positions. All other words still bind the path.
    domain = set(coordinates)
    if not any({coordinates[i] for i in hits} < domain for hits in index.values()):
        return None
    common = set.intersection(*index.values())
    if not common:
        return None
    ids = sorted({coordinates[i] for i in common}, key=lambda c: int(c[1:]))
    witnesses = {word: sorted({node["cell"] for i in common for node in paths[i]
                               if word in anchors[node["cell"]]}) for word in sorted(index)}
    return dict(ids=ids, witnesses=witnesses,
                paths=[[node["cell"] for node in paths[i]] for i in sorted(common)])


def propose(question, table, metadata):
    raw = restore_table(table, metadata)
    question_terms = terms(question)
    return {axis: support(axis_paths(raw[axis + "_root"], raw["texts"]), question_terms, axis)
            for axis in ("left", "top")}

def expanded_rows(sample, plan, *, empty_only=True):
    """Return a separate source view on simple chains, with the old result kept in the audit."""
    from .core import TableState
    from .inference import public
    from .representation import restored_rows
    from .row_abstracts import source_rows

    if sample["dataset"] != "hitab" or sample["id"] != plan["id"] or plan["dataset"] != "hitab":
        raise ValueError("Mismatched HiTab input")
    if plan["status"] != "prepared":
        return None
    ops = plan["operations"]
    if not ops or ops[-1]["op"] != "abstract" or any(
            op["op"] not in ("project", "filter") for op in ops[:-1]):
        return None
    old = restored_rows(sample, plan)
    if old and empty_only:
        return None
    found = propose(sample["question"], sample["table"], sample["_hitab"])
    left, top = found["left"], found["top"]
    old_ids = [r["row_id"] for r in old]
    missing = set(left["ids"] if left else ()) - set(old_ids)
    projected = {f["column"] for f in old[0]["fields"]} if old else set()
    lost_columns = set(top["ids"]) - projected if top and old else set()
    if not missing and not lost_columns:
        return None
    state = TableState.from_table(sample["table"])
    keep = set(old_ids) | missing
    rows = [r for r in source_rows(public(sample), state, []) if r["row_id"] in keep]
    if {r["row_id"] for r in rows} != keep:
        raise ValueError("Row reconstruction mismatch")
    return rows, dict(original_rows=old_ids, original_columns=sorted(projected),
                      row_support=left, column_support=top, missing_columns=sorted(lost_columns),
                      added_rows=[row["row_id"] for row in rows if row["row_id"] in missing])
