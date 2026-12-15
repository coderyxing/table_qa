"""Study what a parallel row repair makes visible, and what a response omits."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from scripts.audit_fetaqa_literals import kind, norm
from scripts.historical_controls import historical
from scripts.recheck_history_readouts import checkpoints, replacement
from tableqa.clustered import paired_freeform
from tableqa.data import digest, read_jsonl
from tableqa.explicit_counts import omitted_count, requests
from tableqa.freeform_replay import same_freeform_report

ROOT = Path("runs/literature-development-20261210")
TRAIN = Path("runs/chapter3-representation-extensions-20261112/raw-fetaqa/data/fetaQA-v1_train.jsonl")
PARENT = "f414d611db247077b3549cbc1bf034972889a972ccaebf4ec1f605f98f9e4586"
CODE = ("tableqa/explicit_counts.py", "scripts/audit_fetaqa_counts.py", "scripts/audit_fetaqa_literals.py")


def evidence(prediction):
    msg = prediction["initial_messages"]
    if prediction["status"] != "ok" or prediction["generation_trace"][0]["messages"] != msg:
        raise ValueError("Missing or inconsistent QA input")
    return json.loads(msg[1]["content"])["evidence"]


def batches():
    verified = json.loads((ROOT / "parallel-verified.json").read_bytes())
    manifest = json.loads((ROOT / "fetaqa-parallel-v1.json").read_bytes())
    policy = json.loads(Path("configs/retained_method_20261123.json").read_bytes())
    if digest(verified) != PARENT or digest(manifest) != verified["protocol"]:
        raise ValueError("Parallel trial changed")
    for b, trial in verified["batches"].items():
        samples, plans, _, base, _ = historical(ROOT, b, "fetaqa", policy)
        arm = trial["arms"]["parallel"]
        (_, changed), = checkpoints(ROOT, "parallel", b, manifest)
        repaired, cost = replacement(base, samples, plans, changed)
        if digest(repaired) != arm["result"] or cost != arm["cost"] or digest(base) != trial["parent"]:
            raise ValueError("Mismatched QA archive")
        yield b, samples, base, repaired, arm["indices"]


def design():
    train = read_jsonl(TRAIN)
    if len(train) != 7326:
        raise ValueError("Unexpected training source")
    usable = []
    for record in train:
        raw = record["table_array"]
        hits = requests(record["question"], record["table_page_title"], dict(headers=raw[0], rows=raw[1:]))
        if len(hits) == 1:
            usable.append(dict(id=record["feta_id"], witness=hits[0]))
    selected = {}
    for b, samples, _, repaired, ids in batches():
        changes = {}
        for i in ids:
            s, p = samples[i], repaired[i]
            receipt = omitted_count(s["question"], s["title"], s["table"], evidence(p), p["answer"])
            if receipt:
                changes[str(i)] = dict(id=s["id"], parent=digest(p), receipt=receipt)
        selected[b] = changes
    return dict(parent=PARENT, changes=selected, training=dict(n=len(train), matched=usable),
                sources={f: sha256(Path(f).read_bytes().replace(b"\r\n", b"\n")).hexdigest() for f in CODE})


def restored_literals(sample, original, repaired):
    """Outcomes only. Count distinct normalized spans per question, not true facts."""
    old, new = evidence(original), evidence(repaired)
    visible = [norm(v) for r in old["rows"] for v in r["values"]]
    visible += [norm(c["header"]) for c in old["columns"]]
    known = [norm(sample["question"]), norm(sample["title"])]
    cells = {r["row_id"]: r["values"] for r in new["rows"]}
    table = sample["table"]
    result = {}
    for r, c in sample["highlighted_cells"]:
        if not (0 <= r <= len(table["rows"]) and 0 <= c < len(table["headers"])):
            raise ValueError("Invalid reference coordinate")
        rid = f"r{r-1}"
        if rid not in cells:
            continue
        raw = table["rows"][r-1][c]
        if digest(raw) != digest(cells[rid][c]):
            raise ValueError("Recovered source changed")
        value = norm(raw)
        if (value.strip() and value in norm(sample["reference"])
                and not any(value in t for t in known + visible)):
            result[value] = kind(str(raw).strip())
    return result


def score(protocol):
    report = {}
    for b, samples, base, repaired, indices in batches():
        updated, observed = repaired.copy(), Counter()
        by_question = []
        changes = protocol["changes"][b]
        for i in indices:
            s, p = samples[i], repaired[i]
            if str(i) in changes:
                record = changes[str(i)]
                if s["id"] != record["id"] or digest(p) != record["parent"]:
                    raise ValueError("Suggestion no longer bound")
                # Keep a new derived prediction. Never relabel the generated answer.
                updated[i] = dict(id=s["id"], dataset="fetaqa", status="ok",
                                  answer=record["receipt"]["answer"], parent=digest(p),
                                  method="explicit-count-v1", training_approved=False)
            literals = restored_literals(s, base[i], p)
            row = {"index": i, "count": len(literals)}
            observed["count"] += len(literals)
            observed["numeric"] += sum(v == "numeric" for v in literals.values())
            for arm, a in (("original", base), ("parallel", repaired), ("completed", updated)):
                text = norm(a[i]["answer"])
                row[arm] = sum(v in text for v in literals)
                observed[arm] += row[arm]
                observed[arm + "_numeric"] += sum(v in text and tag == "numeric" for v, tag in literals.items())
            by_question.append(row)
        if sum(x is not y for x, y in zip(repaired, updated, strict=True)) != len(changes):
            raise ValueError("Unexpected replacement")
        report[b] = dict(restored=dict(observed), details=by_question, predictions=digest(updated),
                         incremental=paired_freeform(samples, repaired, updated),
                         combined=paired_freeform(samples, base, updated))
    return dict(binding=digest(protocol), diagnostic_only=True, human_review=False, batches=report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("freeze", "score"))
    parser.add_argument("--binding")
    args = parser.parse_args()
    protocol = design()
    path = ROOT / "fetaqa-count-v1.json"
    result = protocol
    if args.phase == "score":
        if digest(protocol) != args.binding or json.loads(path.read_bytes()) != protocol:
            raise ValueError("Expected a frozen input")
        result = score(protocol)
        path = ROOT / "fetaqa-count-outcomes-v1.json"
    if not path.exists():
        with path.open("x", encoding="utf8") as f:
            json.dump(result, f, indent=2, allow_nan=False, ensure_ascii=False)
    saved = json.loads(path.read_bytes())
    if not same_freeform_report(result, saved):
        raise ValueError("Changed audit result")
    print(digest(saved))


if __name__ == "__main__":
    main()
