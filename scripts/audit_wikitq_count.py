"""Read out verified counts on two historical cohorts with untouched controls."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.audit_typed_readout import read_cell
from scripts.run_accuracy_study import score
from scripts.run_failure_readout import load_cases
from scripts.run_literature_development import study_inputs
from tableqa.clustered import paired_accuracy
from tableqa.count_denotation import count_readout
from tableqa.data import digest, read_jsonl, write_jsonl
from tableqa.inference import public

ROOT = Path("runs/literature-development-20261210")
OFFICIAL = Path("runs/chapter3-representation-dev-20261112/raw")
EXPECTED = {
    "development": "b9a5ed3ee0b28bc995a272868b013ba791cbb51a2fc70e3fe596def097f29e6e",
    "transfer": "1814560e92f075aea012d0077d033b1c7d8a42b4f3836f1d7a52db363be316e6",
}


def historical(name):
    if name == "development":
        samples, _, _ = study_inputs(ROOT / "inputs", "wikitq")
        source = ROOT / "wiki-retry-20261211/verified-download/result"
        plans, predictions = ([row["baseline"] for row in read_jsonl(source / filename)]
                              for filename in ("teacher-plans.jsonl", "predictions.jsonl"))
        cases = list(zip(samples, plans, predictions, strict=True))
        base = ROOT / "matrix-recovery-archive/wikitq"
    else:
        cases = load_cases(ROOT / "transfer-retained", "wikitq")
        base = ROOT / "transfer-retained/wikitq"
    control = read_jsonl(base / "candidate/predictions.jsonl")
    values = [item["score"] for item in json.loads((base / "candidate/official/scores.json").read_bytes())["scores"]]
    records = [(s, p, original, pred, v)
               for (s, p, original), pred, v in zip(cases, control, values, strict=True)]
    if (digest(cases) != json.loads((base / "report.json").read_bytes())["cases_hash"]
            or len(records) != 100 or digest(records) != EXPECTED[name]):
        raise ValueError("Unmatched historical inputs")
    return records


def new_answer(sample, value, origin):
    return dict(dataset="wikitq", id=sample["id"], answer=[str(value)], status="ok", method=origin)


def evaluate(name, records, output):
    samples, plans, _, control, known = map(list, zip(*records, strict=True))
    variants = {a: control.copy() for a in ("control", "count", "ordered", "combined")}
    witnesses = []
    for i, (s, p, original) in enumerate(zip(samples, plans, control, strict=True)):
        if s["split"] != "validation" or p["id"] != s["id"] or s["id"] != original["id"]:
            raise ValueError("Unpaired historical input")
        # Routing uses the public table, question and executable plan, never reference or prediction.
        count = count_readout(s["question"], s["table"], p["operations"]) if p["status"] == "prepared" else None
        cell = read_cell(dict(public(s), table_id=s["table_id"]), p)
        if count and cell:
            raise ValueError("Conflicting readouts require a separate study")
        if count:
            variants["count"][i] = variants["combined"][i] = new_answer(s, count["value"], "count-v1")
            witnesses.append(dict(index=i, id=s["id"], witness=count, plan=digest(p)))
        elif cell:
            kind, r, c = cell
            value = s["table"]["rows"][int(r[1:])][int(c[1:])]
            variants["ordered"][i] = variants["combined"][i] = new_answer(s, value, "typed-readout-v1")
    output.mkdir(exist_ok=False)
    write_jsonl(output / "samples.jsonl", samples)
    result = {}
    for arm, predictions in variants.items():
        write_jsonl(output / arm / "predictions.jsonl", predictions)
        result[arm] = score(output, arm, samples, OFFICIAL)[2]
    typed = ROOT / ("typed-order-readout-dev-v1" if name == "development" else "typed-order-readout-v1")
    prior = json.loads((typed / "typed/official/scores.json").read_bytes())["scores"]
    if known != result["control"] or result["ordered"] != [item["score"] for item in prior]:
        raise ValueError("Original or typed replay drift")
    for row in witnesses:
        i = row["index"]
        row.update(before=known[i], after=result["count"][i], changed=control[i]["answer"] != variants["count"][i]["answer"])
    paired = {arm: paired_accuracy(samples, known, result[arm]) for arm in variants if arm != "control"}
    paired["count_after_ordered"] = paired_accuracy(samples, result["ordered"], result["combined"])
    return dict(inputs=digest(records), n=len(records), scores={k: sum(v) for k,v in result.items()},
                paired=paired, readouts=witnesses, variants={k:digest(v) for k,v in variants.items()})


def main():
    cohorts = {name: historical(name) for name in EXPECTED}
    for field in ("id", "table_id", "table"):
        a, b = ({digest(s[field]) for s, *_ in rs} for rs in cohorts.values())
        if a & b:
            raise ValueError("Historical overlap")
    with TemporaryDirectory() as temp:
        results = {name: evaluate(name, rows, Path(temp) / name) for name, rows in cohorts.items()}
    path = ROOT / "wikitq-count-readout-v1.json"
    if not path.exists():
        with path.open("x", encoding="utf8") as f:
            json.dump(results, f, indent=2, allow_nan=False, ensure_ascii=False)
    if results != json.loads(path.read_bytes()):
        raise ValueError("Output differs from previous run")
    for name, group in results.items():
        print(name, group["scores"], len(group["readouts"]), group["paired"]["count"]["ci95"])
    print(digest(results))


if __name__ == "__main__":
    main()
