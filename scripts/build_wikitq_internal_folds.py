"""Internal WikiTQ folds outside the QA pool. No official test or answer-based routing."""
from pathlib import Path
import json
from scripts.inventory_unseen_tables import adapt, digest, historical_keys, keys, read_jsonl


def partition(samples, forbidden, n=5):
    groups = {}
    seen = set()
    for s in samples:
        if s["dataset"] != "wikitq" or s["split"] != "train" or s["id"] in seen:
            raise ValueError("Invalid or duplicate training identity")
        seen.add(s["id"])
        k = keys(s)
        if not k.isdisjoint(forbidden):
            continue
        fingerprint = dict(k)["table"]
        groups.setdefault(fingerprint, []).append(s["id"])
    folds = [[] for _ in range(n)]
    loads = [0] * n
    for fp in sorted(groups, key=lambda f: (-len(groups[f]), digest(["wiki-fold-v1", f]))):
        i = min(range(n), key=lambda j: (loads[j], len(folds[j]), j))
        ids = sorted(groups[fp], key=lambda uid: digest(["wiki-item-v1", uid]))
        folds[i].append(dict(table=fp, ids=ids))
        loads[i] += len(ids)
    return folds


def build(root):
    w = root / "chapter3-accuracy-20261112/wikitq-complete"
    a = root / "accuracy-repair-goal-20261113"
    pool = read_jsonl(a / "official-qa-pool-4096-v2-verified/wikitq/records.jsonl")
    used = read_jsonl(a / "completed-512-artifacts-20261115/official-qa-sft/wikitq/records.jsonl")
    samples = list(adapt("wikitq", w / "data/random-split-1-train.tsv", "train", w))
    index = {s["id"]: s for s in samples}
    if len(pool) != 4096 or len(used) != 512 or not {digest(r) for r in used} <= {digest(r) for r in pool}:
        raise ValueError("Unexpected QA exposure")
    forbidden = set()
    identities = {}
    dev = list(adapt("wikitq", w / "data/random-split-1-dev.tsv", "validation", w))
    for s in samples + dev:
        fp = dict(keys(s))["table"]
        if identities.setdefault(s["table_id"], fp) != fp:
            raise ValueError("Inconsistent table identity")
    for s in dev:
        forbidden.update(keys(s))
    counts = []
    for rows in (used, pool):
        if len({r["id"] for r in rows}) != len(rows):
            raise ValueError("Duplicate QA source")
        for r in rows:
            source = index[r["id"]]
            if digest(source) != r["source_sample_hash"]:
                raise ValueError("Source drift")
            forbidden.update(keys(source))
        counts.append(sum(keys(s).isdisjoint(forbidden) for s in samples))
    prior, files = historical_keys(root)
    forbidden.update(prior)
    for s in samples:
        if any(("question:" + ds, str(s["id"])) in prior for ds in ("wikitq", "*")):
            forbidden.update(keys(s))
    folds = partition(samples, forbidden)
    return dict(history=digest(files), after_dev_and_used_then_pool=counts, used=digest(used), pool=digest(pool),
                folds=folds, sizes=[(len(f), sum(len(g["ids"]) for g in f)) for f in folds])


if __name__ == "__main__":
    report = build(Path("runs"))
    print(report["after_dev_and_used_then_pool"], report["sizes"], digest(report))
    path = Path("runs/literature-development-20261210/wiki-internal-folds-screened-v1.json")
    if path.exists():
        if digest(json.loads(path.read_bytes())) != digest(report):
            raise ValueError("Manifest drift")
    else:
        with path.open("x", encoding="utf8") as f:
            json.dump(report, f, indent=2)
