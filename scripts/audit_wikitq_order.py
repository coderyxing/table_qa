"""Freeze and replay source-order diagnostics. No predictions on fresh-v1."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts import audit_wikitq_conditions as conditions
from scripts import audit_wikitq_count as counts
from scripts.run_accuracy_study import score
from tableqa.clustered import paired_accuracy
from tableqa.data import digest, read_jsonl, write_jsonl
from tableqa.order_witness import order_witness

ROOT = counts.ROOT
SOURCES = (*conditions.CODE, "tableqa/order_witness.py", "scripts/audit_wikitq_order.py",
           "scripts/audit_wikitq_count.py", "scripts/audit_typed_readout.py")


def checks(s, h):
    if not h:
        return {}
    t = s["table"]
    swapped = dict(headers=t["headers"][::-1], rows=[r[::-1] for r in t["rows"]])
    moved = order_witness(s["question"], swapped)
    out = dict(column_permutation=bool(moved and (moved["kind"], moved["value"]) ==
                                     (h["kind"], h["value"])))
    if h["kind"] == "neighbor":
        w = h["witness"]
        modified = dict(headers=t["headers"], rows=[r.copy() for r in t["rows"]])
        marker = "Order sentinel"
        modified["rows"][w["selected"][0]][w["column"]] = marker
        read = order_witness(s["question"], modified)
        out["read_neighbor"] = bool(read and read["value"] == marker)
    return out


def design(training, cohorts):
    records = []
    for fold, s in training:
        h = order_witness(s["question"], s["table"])
        records.append(dict(id=s["id"], fold=fold, public=digest([s["question"], s["table"]]),
                            hypothesis=h, stress=checks(s, h)))
    proposals = {}
    for batch, cases in cohorts.items():
        rows = []
        for i, (s, p, *_) in enumerate(cases):
            if p["status"] != "prepared":
                continue
            h = order_witness(s["question"], s["table"], p["operations"])
            if h:
                rows.append(dict(index=i, id=s["id"], parent=digest(p), hypothesis=h, stress=checks(s, h)))
        proposals[batch] = rows
    sources = {k: sha256(Path(k).read_bytes().replace(b"\r\n", b"\n")).hexdigest() for k in SOURCES}
    return dict(sources=sources, folds=conditions.FOLDS, records=records,
                historical=counts.EXPECTED, proposals=proposals)


def replay(batch, cases, proposals, work):
    # Reproduce the two preceding controls, including their prediction digests.
    prior = counts.evaluate(batch, cases, work)
    controls = json.loads((ROOT / "wikitq-count-readout-v1.json").read_bytes())[batch]
    if prior != controls:
        raise ValueError("Prior count/order comparison changed")
    samples = [s for s, *_ in cases]
    recovered = [r[-2] for r in cases]
    combined = read_jsonl(work / "combined/predictions.jsonl")
    if len(cases) != 100 or digest(combined) != controls["variants"]["combined"]:
        raise ValueError("Missing historical predictions")
    scores, detail = {}, []
    for arm, baseline in (("recovery", recovered), ("combined", combined)):
        new = baseline.copy()
        for r in proposals:
            i = r["index"]
            s, p, _, _, _ = cases[i]
            h = r["hypothesis"]
            if (s["id"] != r["id"] or r["parent"] != digest(p) or not h["teacher_bound"]
                    or new[i] is not baseline[i] or recovered[i] != combined[i]):
                raise ValueError("Repeated, mismatched or conflicting proposal")
            new[i] = counts.new_answer(s, h["value"], "order-witness-v1")
        for name, predictions in ((arm, baseline), (arm + "_order", new)):
            if name == "combined":
                old = json.loads((work / name / "official/scores.json").read_bytes())
                scores[name] = [r["score"] for r in old["scores"]]
            else:
                write_jsonl(work / name / "predictions.jsonl", predictions)
                scores[name] = score(work, name, samples, counts.OFFICIAL)[2]
    if scores["recovery"] != [r[-1] for r in cases] or sum(scores["combined"]) != controls["scores"]["combined"]:
        raise ValueError("Score drift")
    for row in proposals:
        i = row["index"]
        detail.append(dict(index=i, kind=row["hypothesis"]["kind"], before=scores["recovery"][i],
                           after=scores["recovery_order"][i]))
    pairs = {a + "_minus_" + b: paired_accuracy(samples, scores[b], scores[a]) for a, b in
             (("recovery_order", "recovery"), ("combined_order", "combined"), ("combined_order", "recovery"))}
    return dict(n=len(samples), scores={k: sum(v) for k, v in scores.items()}, detail=detail,
                pairs=pairs, score_digest=digest(scores))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("phase", choices=["freeze", "score"])
    cli.add_argument("--binding")
    args = cli.parse_args()
    training = conditions.internal()
    cohorts = {batch: counts.historical(batch) for batch in counts.EXPECTED}
    manifest = design(training, cohorts)
    path = ROOT / "wikitq-source-order-v1.json"
    if args.phase == "freeze":
        conditions.save(path, manifest)
        print("internal probe", Counter((r["fold"] == 0, r["hypothesis"]["kind"])
                                        for r in manifest["records"] if r["hypothesis"]))
        for b, entries in manifest["proposals"].items():
            print(b, Counter(r["hypothesis"]["kind"] for r in entries))
        print(digest(manifest))
        return
    if args.binding != digest(manifest) or json.loads(path.read_bytes()) != manifest:
        raise ValueError("Require the saved public proposals and their original digest")
    probe = conditions.evaluate(training, manifest)
    with TemporaryDirectory() as tmp:
        history = {k: replay(k, rows, manifest["proposals"][k], Path(tmp) / k)
                   for k, rows in cohorts.items()}
    report = dict(protocol=digest(manifest), public_training_probe=probe, historical=history,
                  diagnostic_only=True, training_approved=False)
    conditions.save(ROOT / "wikitq-source-order-scores-v1.json", report)
    print(probe["groups"])
    for b, metrics in history.items():
        print(b, metrics["scores"], {k: v["ci95"] for k,v in metrics["pairs"].items()})
    print(digest(report))


if __name__ == "__main__":
    main()
