"""Compare five fixed readouts on the same eight historical HiTab tables.

The intersection and per-comparison masks depend on the inputs only. This is
a repeated-measures diagnostic. It does not select an answer or change a route.
"""
import argparse
import json
from pathlib import Path

from scripts.audit_fresh_boundaries import transitions
from scripts.freeze_hitab_axis_support import BINDING, clean, proposals
from scripts.historical_controls import historical
from scripts.recheck_history_readouts import PILOTS, checkpoints, compare
from tableqa.clustered import paired_accuracy, table_groups
from tableqa.data import digest
from tableqa.hitab_empty_path import paired_messages
from tableqa.hitab_evaluation import OfficialHiTabScorer


PROTOCOLS = {"empty": "451e0303b0ef0a9658ab0ad5d171f25cbacc782673cb2782449291ec94fa1b8c",
             "support": BINDING}
# First arm is the comparator. Each contrast reports the second minus the first.
CONTRASTS = (("matched", "context"), ("full_paths", "paths"), ("matrix", "full_paths"),
             ("matrix", "paths"), ("paths", "matched"))
BATCHES = ("development", "transfer")


def index_by_question(rows):
    by_index = {r["index"]: r for r in rows}
    if len(by_index) != len(rows) or len(set(r["id"] for r in rows)) != len(rows):
        raise ValueError("Duplicate historical question")
    return by_index


def common_rows(left, right):
    a, b = index_by_question(left), index_by_question(right)
    for i in sorted(a.keys() & b.keys()):
        if (a[i]["id"], a[i]["plan"], a[i]["remaining_repairs"]) != (
                b[i]["id"], b[i]["plan"], b[i]["remaining"]):
            raise ValueError("Unequal historical inputs")
        yield i, a[i], b[i]


def design(root, manifests, policy):
    for pilot, expected in PROTOCOLS.items():
        if digest(manifests[pilot]) != expected:
            raise ValueError("Unrecognized pilot manifest")
    cases, samples, counts = [], [], {}
    for batch in BATCHES:
        source, plans, _, controls, _ = historical(root, batch, "hitab", policy)
        left = manifests["empty"][batch]["rows"]
        right = manifests["support"]["batches"][batch]
        pairs = list(common_rows(left, right))
        counts[batch] = dict(common=len(pairs), unique=len(left) + len(right) - len(pairs))
        for i, a, b in pairs:
            s, p = source[i], plans[i]
            if (a["id"] != s["id"] or a["plan"] != digest(p)
                    or a["control"] != digest(controls[i])):
                raise ValueError("Control drift")
            matched, _ = paired_messages(clean(s), p)
            words, _ = proposals(clean(s), p)
            prompts = {**matched, **words}
            if {k: digest(m) for k, m in prompts.items()} != {**a["prompts"], **b["prompts"]}:
                raise ValueError("Changed messages")
            if (matched["matched"][0] != matched["context"][0] or
                    words["paths"][0] != words["full_paths"][0] or
                    matched["matched"][0] == words["paths"][0]):
                raise ValueError("Changed instruction contrast")
            samples.append(s)
            cases.append(dict(batch=batch, index=i, id=s["id"], plan=a["plan"],
                              same_user=matched["matched"][1:] == words["paths"][1:],
                              tokens={**a["tokens"], **b["tokens"]}))
    if len(cases) != 8 or len(table_groups(samples)) != 8 or sum(r["same_user"] for r in cases) != 4:
        raise ValueError("Unexpected overlap or repeated table")
    return dict(pilots=PROTOCOLS, counts=counts, cases=cases, contrasts=[list(x) for x in CONTRASTS]), samples


def contrast(samples, cases, scores, a, b):
    """Isolate the explanatory instruction only when the remaining messages match."""
    if (a, b) not in CONTRASTS or len(samples) != len(cases) or len(cases) != len(scores):
        raise ValueError("Unregistered or incomplete comparison")
    indices = [i for i, c in enumerate(cases) if (a, b) != ("paths", "matched") or c["same_user"]]
    va = [scores[i][a] for i in indices]
    vb = [scores[i][b] for i in indices]
    return dict(a=a, b=b, ids=[cases[i]["id"] for i in indices],
                correct=[sum(va), sum(vb)], transitions=transitions(va, vb),
                tokens=[sum(cases[i]["tokens"][arm] for i in indices) for arm in (a, b)],
                paired=paired_accuracy([samples[i] for i in indices], va, vb))


def score(root, manifests, protocol, samples):
    results, bindings = {}, {}
    for pilot, manifest in manifests.items():
        server = json.loads((root / f"{pilot}-server-score.json").read_bytes())
        checked = json.loads((root / f"{pilot}-verified.json").read_bytes())
        if compare(root, pilot, server) != checked:
            raise ValueError("Historical outcome no longer matches local replay")
        bindings[pilot] = digest(checked)
        for batch in BATCHES:
            for arm, changed in checkpoints(root, pilot, batch, manifest):
                results[batch, arm] = dict(changed)
    scorer = OfficialHiTabScorer(root / "inputs/hitab/official")
    scores = []
    for s, case in zip(samples, protocol["cases"], strict=True):
        row = {}
        for arm, tokens in case["tokens"].items():
            pred = results[case["batch"], arm][case["index"]]
            if (pred["id"] != s["id"] or pred["common_preparation_hash"] != case["plan"]
                    or pred["generation_trace"][0]["response"]["input_tokens"] != tokens):
                raise ValueError("Mismatched prediction or budget")
            row[arm] = scorer.score(pred["answer"], s["reference"], status=pred["status"])
        scores.append(row)
    scorer.verify_sources()
    return dict(protocol=digest(protocol), replays=bindings, diagnostic_only=True, scores=scores,
                comparisons=[contrast(samples, protocol["cases"], scores, *pair) for pair in CONTRASTS])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("phase", choices=("freeze", "score"))
    args = parser.parse_args()
    policy = json.loads(Path("configs/retained_method_20261123.json").read_bytes())
    manifests = {k: json.loads((args.root / (PILOTS[k][2] + ".json")).read_bytes()) for k in PROTOCOLS}
    protocol, samples = design(args.root, manifests, policy)
    path = args.root / "hitab-overlap-v1.json"
    result = protocol
    if args.phase == "score":
        if json.loads(path.read_bytes()) != protocol:
            raise ValueError("Protocol changed")
        result = score(args.root, manifests, protocol, samples)
        path = args.root / "hitab-overlap-results-v1.json"
    if not path.exists():
        with path.open("x", encoding="utf8") as f:
            json.dump(result, f, indent=2, ensure_ascii=False, allow_nan=False)
    if json.loads(path.read_bytes()) != result:
        raise ValueError("Existing output differs")
    print(digest(result))


if __name__ == "__main__":
    main()
