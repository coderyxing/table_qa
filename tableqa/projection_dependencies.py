"""Diagnostic column dependencies. Never consume references or archived predictions."""
import re


def expand(sample, columns):
    """Add named header dependencies and source cells of retained merged ranges."""
    table = sample["table"]
    headers = table["headers"]
    width = sample.get("_hitab", {}).get("raw_width", len(headers))
    keep = {int(c[1:]) for c in columns if re.fullmatch(r"c[0-9]+", c)}
    if len(keep) != len(columns) or not keep or max(keep) >= width:
        raise ValueError("Expected distinct original columns")
    reasons = {}

    def add(index, reason):
        if index not in keep:
            keep.add(index)
            reasons[f"c{index}"] = reason

    question = set(re.findall(r"\w+", sample["question"].casefold()))
    if "_hitab" in sample:
        from tableqa.hitab import public_structure
        ranges = [item["range"] for item in public_structure(sample)["merged_regions"]]
        while True:
            previous = len(keep)
            for _, _, left, right in ranges:
                if any(left <= i <= right for i in keep):
                    add(left, "merged_source")
            if previous == len(keep):
                break
    else:
        for i, label in enumerate(headers):
            terms = set(re.findall(r"\w+", label.casefold()))
            if any(len(w) >= 4 for w in terms & question):
                add(i, "header_overlap")
    return [f"c{i}" for i in sorted(keep)], reasons
