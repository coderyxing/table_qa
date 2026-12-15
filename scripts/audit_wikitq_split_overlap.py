"""Count WikiTQ split overlap using identities only. Never load the test split."""
from pathlib import Path
from scripts.inventory_unseen_tables import adapt, digest, historical_keys, keys, select
import json


def audit(root):
    wiki = root / "chapter3-accuracy-20261112/wikitq-complete"
    prior, sources = historical_keys(root)
    train = set()
    for s in adapt("wikitq", wiki / "data/random-split-1-train.tsv", "train", wiki):
        train.update(keys(s))
    report = {}
    pooled = {}
    for i in range(1, 6):
        pool = list(adapt("wikitq", wiki / f"data/random-split-{i}-dev.tsv", "validation", wiki))
        for s in pool:
            if s["id"] in pooled and keys(pooled[s["id"]]) != keys(s):
                raise ValueError("Question changed table across splits")
            pooled[s["id"]] = s
        report[str(i)] = counts(pool, train, prior)
    report["union"] = counts(list(pooled.values()), train, prior)
    return dict(splits=report, prior_files=len(sources), prior_digest=digest(sources))


def counts(pool, train, prior):
    result = {}
    for name, t, p in (("raw", set(), set()), ("exclude_train1", train, set()),
                       ("exclude_history", train, prior)):
        a = select(pool, "wikitq", t, p)
        result[name] = [a["questions"], a["distinct_tables"]]
    return result


if __name__ == "__main__":
    print(json.dumps(audit(Path("runs"))))
