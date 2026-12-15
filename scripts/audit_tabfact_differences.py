"""Freeze public difference witnesses, then measure coverage and historical changes."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path

from scripts import audit_tabfact_branches as branches
from tableqa.clustered import paired_accuracy
from tableqa.data import digest, table_fingerprint
from tableqa.difference_witness import claim, difference_witness
from tableqa.evaluation import diagnostic_score

TRAIN = Path("runs/chapter3-representation-extensions-20261112/raw-tabfact")
ROOT = branches.ROOT / "tabfact-comparison-branches-v1"
CONTROL = "5fe03d1a96e4b85740a39d2ad10fa1a8ef45c3db278d0afc8e086cb9672bee15"
CODE = ("tableqa/difference_witness.py", "tableqa/comparison_branches.py", "tableqa/core.py",
        "tableqa/row_abstracts.py", "scripts/audit_tabfact_differences.py")


def fold(table_id):
    return "design" if int(sha256(table_id.encode()).hexdigest(), 16) % 10 == 0 else "other"


def load_training():
    data = json.loads((TRAIN / "tokenized_data/train_examples.json").read_bytes())
    ids = json.loads((TRAIN / "data/train_id.json").read_bytes())
    if set(data) != set(ids) or len(ids) != len(data) or len(data) != 13182:
        raise ValueError("Expected the original TabFact training split")
    return data


def read_table(tid):
    parent = (TRAIN / "data/all_csv").resolve()
    path = (parent / tid).resolve()
    if path.parent != parent:
        raise ValueError("Invalid table ID")
    with path.open(encoding="utf8", newline="") as f:
        cells = list(csv.reader(f, delimiter="#"))
    return dict(headers=cells[0], rows=cells[1:])


def stress(question, table, candidate):
    """Coordinate permutations must preserve the assertion. A removed value cannot."""
    flipped = dict(headers=table["headers"][::-1], rows=[r[::-1] for r in reversed(table["rows"])])
    alt = difference_witness(question, flipped)
    if not alt or any(alt[key] != candidate[key] for key in ("claim", "observed", "answer")):
        raise ValueError("Permutation changed comparison")
    for op in candidate["operands"]:
        rid, cid = (int(part[1:]) for part in op["cell"].split(":"))
        altered = dict(headers=table["headers"], rows=[r[:] for r in table["rows"]])
        altered["rows"][rid][cid] = "-"
        if difference_witness(question, altered) is not None:
            raise ValueError("Lost operand overlooked")
    return 3


def screen(questions, loader):
    sizes, parsed, accepted = Counter(), Counter(), []
    for tid in sorted(questions):
        group = fold(tid)
        sizes[group] += len(questions[tid])
        table = None
        for i, q in enumerate(questions[tid]):
            if claim(q) is None:
                continue
            parsed[group] += 1
            if table is None:
                table = loader(tid)
            h = difference_witness(q, table)
            if h is not None:
                accepted.append(dict(table_id=tid, index=i, group=group, hypothesis=h,
                                     fingerprint=table_fingerprint(table), checks=stress(q, table, h)))
    return dict(questions=digest(questions), eligible=dict(sizes), parsed=dict(parsed), records=accepted)


def design(questions, manifest):
    if digest(manifest) != branches.BINDING:
        raise ValueError("Unexpected parent manifest")
    probes = screen(questions, read_table)
    proposals = []
    for r in manifest["cases"]:
        s = r["sample"]
        h = difference_witness(s["question"], s["table"], r["plan"]["operations"])
        if h is not None:
            if not h["teacher_bound"]:
                raise ValueError("Missing teacher binding")
            proposals.append(dict(batch=r["batch"], index=r["index"], parent=r["parent"], id=s["id"],
                                  hypothesis=h, checks=stress(s["question"], s["table"], h)))
    sources = {p: sha256(Path(p).read_bytes().replace(b"\r\n", b"\n")).hexdigest() for p in CODE}
    return dict(sources=sources, training=probes, parent=branches.BINDING, control=CONTROL, changes=proposals)


def training_score(probes, data):
    detail = []
    for r in probes["records"]:
        tid, i = r["table_id"], r["index"]
        q, labels, _ = data[tid]
        if len(q) != len(labels) or type(labels[i]) is not int or labels[i] not in (0, 1):
            raise ValueError("Bad training reference")
        correct = r["hypothesis"]["answer"] == labels[i]
        detail.append(dict(table_id=tid, index=i, group=r["group"], correct=correct,
                           fingerprint=r["fingerprint"], measure=r["hypothesis"]["claim"]["measure"]))
    baseline = {r["fingerprint"] for r in detail if r["group"] == "design"}
    summary = {}
    for group in ("design", "other"):
        rows = [r for r in detail if r["group"] == group]
        summary[group] = dict(n=probes["eligible"][group], parsed=probes["parsed"].get(group, 0),
                              selected=len(rows), correct=sum(r["correct"] for r in rows),
                              tables=len({r["fingerprint"] for r in rows}),
                              shared_with_design=sum(r["fingerprint"] in baseline for r in rows)
                              if group == "other" else 0)
    return dict(rows=detail, summary=summary)


def historical_score(changes):
    verified = json.loads((ROOT / "verified.json").read_bytes())
    if digest(verified) != CONTROL:
        raise ValueError("Unexpected verified historical control")
    results = {}
    for batch, previous in verified["batches"].items():
        cases, controls = branches.inputs(batch)
        samples = [s for s, _, _ in cases]
        base = [diagnostic_score(b, s) for b, s in zip(controls, samples, strict=True)]
        pair = base.copy()
        eligible = set()
        for row in previous["details"]:
            eligible.add(row["index"])
            pair[row["index"]] = row["pair"]["correct"]
        if paired_accuracy(samples, base, pair) != previous["paired"]["pair"]:
            raise ValueError("Branch control drift")
        new = pair.copy()
        accepted = []
        for r in changes:
            if r["batch"] != batch:
                continue
            i = r["index"]
            if i not in eligible or r["id"] != samples[i]["id"] or r["parent"] != digest(cases[i][1]):
                raise ValueError("Unexpected intervention")
            eligible.remove(i)
            new[i] = diagnostic_score(dict(status="ok", answer=r["hypothesis"]["answer"]), samples[i])
            accepted.append(i)
        results[batch] = dict(indices=accepted, versus_pair=paired_accuracy(samples, pair, new),
                              versus_recovery=paired_accuracy(samples, base, new),
                              gains=[i for i in accepted if new[i] > pair[i]],
                              losses=[i for i in accepted if new[i] < pair[i]])
    if sum(len(b["indices"]) for b in results.values()) != len(changes):
        raise ValueError("Unknown intervention batch")
    return results


def record(path, doc):
    if not path.exists():
        with path.open("x", encoding="utf8") as f:
            json.dump(doc, f, indent=2, allow_nan=False, ensure_ascii=False)
    if json.loads(path.read_bytes()) != doc:
        raise ValueError("Existing report differs")
    print(digest(doc))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("freeze", "score"))
    parser.add_argument("--binding")
    args = parser.parse_args()
    data = load_training()
    inputs = {k: v[0] for k, v in data.items()}
    doc = design(inputs, json.loads((ROOT / "branch-cases.json").read_bytes()))
    path = ROOT / "difference-v1.json"
    if args.phase == "freeze":
        record(path, doc)
        return
    if args.binding != digest(doc) or json.loads(path.read_bytes()) != doc:
        raise ValueError("Expected previously frozen public inputs")
    report = dict(protocol=args.binding, diagnostic_only=True,
                  training=training_score(doc["training"], data),
                  historical=historical_score(doc["changes"]))
    record(ROOT / "difference-outcomes-v1.json", report)


if __name__ == "__main__":
    main()
