"""Reconstruct the locked validation subset and exercise the retained planner without GPU."""
from pathlib import Path
import hashlib
import json

from scripts.inventory_unseen_tables import keys
from scripts.run_literature_development import PLAN_FIXTURE, prepare_selected, cfg, ReplayModel
from tableqa.data import adapt, digest, read_jsonl, write_jsonl
from tableqa.hitab import HiTabSource


def selected(root, ds, spec):
    rows = spec["selected"]
    if digest(rows) != spec["selected_digest"]:
        raise ValueError("Manifest mismatch")
    lookup = {r["id"]: r["table_id"] for r in rows}
    if ds == "hitab":
        source = HiTabSource(root / "hitab-extension-20261117/raw", "validation")
        pool = (source.sample(uid) for uid in lookup)
    elif ds == "wikitq":
        wiki = root / "chapter3-accuracy-20261112/wikitq-complete"
        pool = adapt(ds, wiki / "data/random-split-1-dev.tsv", "validation", wiki)
    else:
        pool = read_jsonl(root / "chapter3-representation-extensions-20261112" / f"{ds}-candidates.jsonl")
    found, seen = {}, set()
    for s in pool:
        uid = str(s["id"])
        if uid not in lookup:
            continue
        if (s["split"] != "validation" or s["dataset"] != ds or s["table_id"] != lookup[uid]
                or uid in found or not seen.isdisjoint(keys(s))):
            raise ValueError((ds, uid))
        seen.update(keys(s))
        found[uid] = s
    if len(found) != len(rows):
        raise ValueError("Missing or duplicate validation IDs")
    return [found[r["id"]] for r in rows]


def main():
    root = Path("runs")
    folder = root / "literature-development-20261210"
    manifest = json.loads(Path("docs/fresh-v1-manifest.json").read_text())
    src = (folder / "fresh-v1-screened.json").read_bytes()
    if (hashlib.sha256(src).hexdigest() != manifest["inventory_sha256"]
            or json.loads(src)["counts"] != manifest["datasets"]):
        raise ValueError("Changed inventory")
    policy = json.loads(Path("configs/retained_method_20261123.json").read_text(encoding="utf8"))
    bundle = {}
    for ds, spec in manifest["datasets"].items():
        samples = selected(root, ds, spec)
        for s in samples:
            p = prepare_selected(s, ReplayModel([PLAN_FIXTURE, PLAN_FIXTURE]), cfg(), policy)
            if p["id"] != s["id"] or p["dataset"] != ds or p["status"] != "prepared":
                raise ValueError((s["id"], p.get("status"), p.get("error")))
        bundle[ds] = samples
        print(ds, len(samples), digest(samples))
    dest = folder / "fresh-v1/inputs"
    dest.mkdir(parents=True, exist_ok=False)
    for ds, samples in bundle.items():
        (dest / ds).mkdir()
        file = dest / ds / "samples.jsonl"
        write_jsonl(file, samples)
        if digest(read_jsonl(file)) != digest(samples):
            raise ValueError(ds)
    (dest / "bindings.json").write_text(json.dumps({k: digest(v) for k,v in bundle.items()}, indent=2))


if __name__ == "__main__":
    main()

