"""Lossless coordinate references for HiTab initial planning. No projected states."""
from copy import deepcopy
import json
import re

from .hitab_serialization import dump, LEGEND, VERSION

SCHEMA = {"version": "grid-references-v1", "legend": (
    "Header paths contain rN:cM references to raw grid cells, in ancestor order. "
    "Read labels directly at those coordinates. Header arrays are [column,top_paths,optional_left_cells]. "
    "Merged ranges are inclusive [first_row,last_row,first_column,last_column], anchored at top left. "
    "Only the intersection with the visible grid applies."
)}


def transform(payload, *, decode=False):
    obj = deepcopy(payload)
    state = obj["state"]
    rows = state["rows"]
    structure = obj["hierarchical_structure"]
    h, w = structure["raw_shape"]
    old = {"version": VERSION, "legend": LEGEND}
    if (obj["structure_encoding"] != (SCHEMA if decode else old)
            or state["columns"] != [f"c{i}" for i in range(w + 2)]
            or state["row_ids"] != [f"r{i}" for i in range(h)]
            or len(rows) != h or any(len(row) != w + 2 for row in rows)
            or obj["history"] or obj["evidence"]):
        raise ValueError("Only intact initial HiTab grids are eligible")

    def node(item):
        ref = item if decode else item[0]
        match = re.fullmatch(r"r([0-9]+):c([0-9]+)", ref)
        if not match:
            raise ValueError("Invalid grid coordinate")
        r, c = map(int, match.groups())
        if r >= h or c >= w:
            raise ValueError("Reference outside raw grid")
        expanded = [ref, rows[r][c]]
        if not decode and dump(expanded) != dump(item):
            raise ValueError("Header differs from its source")
        return expanded if decode else ref

    def paths(values):
        return [[node(item) for item in path] for path in values]

    for row in rows:
        row[w] = paths(row[w])
    for col in range(w):
        header = state["original_headers"][f"c{col}"]
        header[1] = paths(header[1])
        if len(header) == 3:
            header[2] = [node(item) for item in header[2]]
    ranges = []
    for region in structure["merged_regions"]:
        bounds = region if decode else region["range"]
        r, end_r, c, end_c = bounds
        if not (0 <= r < h and 0 <= c < w and r <= end_r and c <= end_c):
            raise ValueError("Invalid merged range")
        expanded = dict(range=bounds, anchor_cell=f"r{r}:c{c}", anchor_value=rows[r][c])
        if end_r >= h or end_c >= w:
            expanded["visible_intersection"] = [r, min(end_r, h-1), c, min(end_c, w-1)]
        if not decode and region != expanded:
            raise ValueError("Inconsistent merged region")
        ranges.append(expanded if decode else bounds)
    structure["merged_regions"] = ranges
    obj["structure_encoding"] = deepcopy(old if decode else SCHEMA)
    return obj


def encode_prompt(messages):
    source = json.loads(messages[1]["content"])
    packed = transform(source)
    if dump(transform(packed, decode=True)) != dump(source):
        raise ValueError("Non-reversible prompt")
    result = deepcopy(messages)
    result[1]["content"] = dump(packed)
    return result

RUN_SCHEMA = {"version": "grid-axis-runs-v1", "legend": SCHEMA["legend"] + (
    " Row index i is ri. Rows omit two derived columns. Each inclusive axis run "
    "[first,last,axis,paths] supplies @axis_presence and @left_header_paths for each row. "
    "In paths, self means that row c0. All column IDs remain usable."
)}


def _replace(paths, source, target):
    return [[target if node == source else node for node in path] for path in paths]


def unpack_runs(packed):
    obj = deepcopy(packed)
    if obj["structure_encoding"] != RUN_SCHEMA:
        raise ValueError("Invalid run schema")
    state = obj["state"]
    h, w = obj["hierarchical_structure"]["raw_shape"]
    rows = state["rows"]
    if len(rows) != h or any(len(row) != w for row in rows):
        raise ValueError("Raw matrix shape mismatch")
    pos = 0
    for first, last, axis, paths in state.pop("axis_runs"):
        if first != pos or not first <= last < h:
            raise ValueError("Noncontiguous row metadata")
        for i in range(first, last + 1):
            rows[i].extend([_replace(paths, "self", f"r{i}:c0"), axis])
        pos = last + 1
    if pos != h:
        raise ValueError("Incomplete row metadata")
    state["row_ids"] = [f"r{i}" for i in range(h)]
    state["row_format"] = "value arrays aligned to columns; row_ids aligned to rows"
    obj["structure_encoding"] = deepcopy(SCHEMA)
    return transform(obj, decode=True)


def encode_runs(messages):
    source = json.loads(messages[1]["content"])
    obj = transform(source)
    state = obj["state"]
    del state["row_ids"], state["row_format"]
    runs = []
    for i, row in enumerate(state["rows"]):
        paths, axis = row[-2:]
        del row[-2:]
        entry = [axis, _replace(paths, f"r{i}:c0", "self")]
        if runs and runs[-1][2:] == entry:
            runs[-1][1] = i
        else:
            runs.append([i, i, *entry])
    state["axis_runs"] = runs
    obj["structure_encoding"] = deepcopy(RUN_SCHEMA)
    if unpack_runs(obj) != source:
        raise ValueError("Run compression changed source")
    result = deepcopy(messages)
    result[1]["content"] = dump(obj)
    return result
