"""Stress an already fixed order probe on the rest of WikiTQ split-1 training.

These are exposed training tables. No model inference, official test, method
selection, claims of independence, or harvesting of new training examples.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from scripts.audit_wikitq_conditions import FOLDS, ROOT, SOURCE, evaluate, save
from scripts.audit_wikitq_order import checks
from scripts.inventory_unseen_tables import adapt, digest, keys, read_jsonl, table_fingerprint
from tableqa.order_witness import order_witness

ORDER = "1b24a8f619f04bbf9698582ff79583332963ae4adf42cc6fcd3d7661343c8fb9"


def remaining():
    original = json.loads((ROOT / "wikitq-source-order-v1.json").read_bytes())
    previous = json.loads((ROOT / "wiki-internal-folds-screened-v1.json").read_bytes())
    if digest(original) != ORDER or digest(previous) != FOLDS:
        raise ValueError("Unexpected prior design")
    for path, expected in original["sources"].items():
        if sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest() != expected:
            raise ValueError("Previously frozen program changed")
    rows = list(adapt("wikitq", SOURCE / "data/random-split-1-train.tsv", "train", SOURCE))
    by_id = {s["id"]: s for s in rows}
    if len(rows) != 11321 or len(by_id) != len(rows) or any(s["split"] != "train" for s in rows):
        raise ValueError("Unexpected split")
    prior = [by_id[r["id"]] for r in original["records"]]
    if len(prior) != 1160:
        raise ValueError("Unexpected fold coverage")
    forbidden = set()
    for s in prior:
        forbidden.update(keys(s))
    for s in adapt("wikitq", SOURCE / "data/random-split-1-dev.tsv", "validation", SOURCE):
        forbidden.update(keys(s))
    pool = read_jsonl(Path("runs/accuracy-repair-goal-20261113/official-qa-pool-4096-v2-verified")
                      / "wikitq/records.jsonl")
    if digest(pool) != previous["pool"]:
        raise ValueError("Unknown training pool")
    pool_tables = set()
    for record in pool:
        s = by_id[record["id"]]
        if record["source_sample_hash"] != digest(s):
            raise ValueError("Changed parent")
        pool_tables.update(keys(s))
    for s in rows:
        ident = keys(s)
        if ident.isdisjoint(forbidden):
            yield (int(ident.isdisjoint(pool_tables)), s)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("freeze", "score"))
    parser.add_argument("--binding")
    args = parser.parse_args()
    pairs = list(remaining())
    records = []
    for group, sample in pairs:
        q, table = sample["question"], sample["table"]
        h = order_witness(q, table)
        records.append(dict(fold=group, id=sample["id"], public=digest([q, table]),
                            hypothesis=h, stress=checks(sample, h) if h else {}))
    path = ROOT / "wikitq-order-pool-v1.json"
    manifest = dict(fixed_program=ORDER, records=records,
                    driver=sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest())
    if args.phase == "freeze":
        save(path, manifest)
        print("covered by kind", Counter(r["hypothesis"]["kind"] for r in records if r["hypothesis"]))
        print("total", len(pairs), "tables", len({table_fingerprint(s["table"]) for _, s in pairs}))
        return
    if args.binding != digest(manifest) or json.loads(path.read_bytes()) != manifest:
        raise ValueError("Need the saved pre-score input digest")
    result = evaluate(pairs, manifest)
    # Reuse the existing two-way scorer. Rename its slots to reflect this split.
    result["groups"] = dict(qa_pool_tables=result["groups"]["design"],
                            remaining_training_tables=result["groups"]["internal"])
    result["exposure"] = "training-only, fold 0 = QA pool table, fold 1 = remaining training table"
    result["table_count"] = len({table_fingerprint(s["table"]) for _, s in pairs})
    save(ROOT / "wikitq-order-pool-scores-v1.json", result)
    print(result["groups"])


if __name__ == "__main__":
    main()
