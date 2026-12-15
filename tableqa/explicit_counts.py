"""Optional, narrow FeTaQA readout for an omitted count in delivered evidence.

This produces a separate source-linked suggestion, never an assessment of the
other claims in the original answer. No reference text or highlights are inputs.
"""
import re

from .data import digest

_LABEL = re.compile(r"(?:total )?(?:no\.?|number) of ([a-z]{2,25}s|people|children)")
_INTEGER = re.compile(r"(?:0|[1-9][0-9]{0,11}|[1-9][0-9]{0,2}(?:,[0-9]{3}){1,3})")
_EXCLUDE = re.compile(
    r"\b(?:not|never|neither|without|except|excluding|difference|minus|remaining|average|mean|"
    r"percent|percentage|ratio|per|more|fewer|less|above|below|increase|decrease|combined|"
    r"compare|compared|before|after|maximum|minimum|which|either|or)\b"
)


def _words(text):
    return " ".join(text.casefold().split()) if isinstance(text, str) else ""


def _mentions(text, phrase):
    return re.search(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", text) is not None


def requests(question, title, table):
    """Match a count request to a unique, unscaled total with a single row label."""
    q = _words(question)
    entity = _words(title).partition(",")[0].strip()
    if not entity or not _mentions(q, entity) or _EXCLUDE.search(q):
        return []
    headers = [_words(h) for h in table["headers"]]
    totals = [j for j, h in enumerate(headers) if h in {"total", "count", "number"}]
    if len(totals) != 1 or any(len(r) != len(headers) for r in table["rows"]):
        return []
    total = totals[0]
    labels = {}
    for i, row in enumerate(table["rows"]):
        for j, val in enumerate(row):
            match = _LABEL.fullmatch(_words(val))
            if match and j != total:
                labels.setdefault(match[1], []).append((i, j))
    out = []
    for noun, locations in labels.items():
        if len(locations) != 1 or not re.search(r"\b(?:number of|how many) " + noun + r"\b", q):
            continue
        i, j = locations[0]
        row = table["rows"][i]
        raw = row[total]
        if (not isinstance(raw, str) or not _INTEGER.fullmatch(raw) or raw == "1"
                or any(_words(v) not in {"", "-", "–", "—", "n/a"} or
                       (v is not None and not isinstance(v, str))
                       for k, v in enumerate(row) if k not in {j, total})):
            continue
        out.append(dict(row_id=f"r{i}", label_cell=f"r{i}:c{j}", cell=f"r{i}:c{total}",
                        label=row[j], value=raw, noun=noun, entity=entity))
    return out


def omitted_count(question, title, table, evidence, answer):
    """Abstain on repeated keys, missing provenance, or possible conflicting text."""
    if not isinstance(answer, str) or not answer.strip() or not isinstance(evidence, dict):
        return None
    options = requests(question, title, table)
    if len(options) != 1:
        return None
    item = options[0]
    body = _words(answer)
    noun = item["noun"]
    if (not _mentions(body, item["entity"]) or _mentions(body, noun)
            or (noun.endswith("s") and _mentions(body, noun[:-1]))
            or _mentions(body.replace(",", ""), item["value"].replace(",", ""))):
        return None
    columns = [dict(column=f"c{i}", header=h) for i, h in enumerate(table["headers"])]
    rows = evidence.get("rows")
    if evidence.get("columns") != columns or not isinstance(rows, list):
        return None
    ids = set()
    for row in rows:
        if not isinstance(row, dict):
            return None
        rid = row.get("row_id")
        if not isinstance(rid, str) or not re.fullmatch(r"r(?:0|[1-9][0-9]{0,8})", rid):
            return None
        idx = int(rid[1:])
        if idx >= len(table["rows"]) or rid in ids or digest(row.get("values")) != digest(table["rows"][idx]):
            return None
        ids.add(rid)
    if item["row_id"] not in ids:
        return None
    suffix = f"The table lists {item['value']} {noun}."
    separator = " " if answer.rstrip().endswith((".", "?", "!")) else ". "
    return dict(source=digest([question, title, table, evidence, answer]), witness=item,
                addition=suffix, answer=answer.rstrip() + separator + suffix)
