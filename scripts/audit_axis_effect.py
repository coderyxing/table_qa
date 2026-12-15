"""Account for HiTab pilot changes on the 18 exposed development questions."""
import argparse
import json
from pathlib import Path

from scripts.audit_fresh_budget import charge, check_prompt
from scripts.retained_tokenizers import load
from scripts.run_hitab_axis_pilot import cohort, checkpoint, digest, OfficialHiTabScorer, verify_pair
from tableqa.clustered import paired_accuracy


def totals():
    return dict(generations=0, input_tokens=0, output_tokens=0, overflow=0)


def verify_totals(scored, samples, call_rows):
    details = scored["details"]
    before = [r["control"] for r in details]
    after = [r["candidate"] for r in details]
    pair = paired_accuracy(samples, before, after)
    fallbacks = sum(r["fallback"] for r in call_rows)
    expected = dict(n=len(samples), control=sum(before), candidate=sum(after),
                    eligible=len(call_rows), costs=call_rows, fallbacks=fallbacks,
                    prepared=len(call_rows) - fallbacks, paired=pair,
                    wins=sum(a < b for a, b in zip(before, after, strict=True)),
                    losses=sum(a > b for a, b in zip(before, after, strict=True)),
                    exposed_correct=sum(r["control"] for r in details if r["eligible"]))
    if any(scored.get(k) != v for k, v in expected.items()):
        raise ValueError("Server totals or call counts disagree with local replay")
    return pair


def audit(root, scored=None):
    policy = json.loads(Path("configs/retained_method_20261123.json").read_bytes())
    rows, adapter = cohort(root, policy)
    key = digest(["axis-pilot-v1", rows, policy, adapter])
    if key != "e43ab721e1d7bdb3872a83488c7d4d08a9d7c96441afecb3f0bc08d71b42324d":
        raise ValueError("Unexpected cohort binding")
    scorer = OfficialHiTabScorer(root / "inputs/hitab/official")
    costs = {name: totals() for name in ("control_qa", "teacher", "candidate_qa")}
    samples, control, candidate, details = [], [], [], []
    folder = root / "hitab-axis-pilot-v1"
    call_rows = []
    if scored is not None:
        expected_files = {f"{phase}-{i}.json" for i, row in enumerate(rows) if row[3]
                          for phase in ("plan", "answer")}
        if {p.name for p in folder.glob("*.json")} != expected_files:
            raise ValueError("Unexpected or missing pilot checkpoints")
        teacher, qa = load("teacher"), load("qa")

    def missing():
        raise ValueError("Missing checkpoint")

    for i, (s, spec, old, exposed) in enumerate(rows):
        if not exposed:
            continue
        samples.append(s)
        charge(costs["control_qa"], old)
        control.append(scorer.score(old["answer"], s["reference"], status=old["status"]))
        if scored is None:
            continue
        plan = checkpoint(folder / f"plan-{i}.json", digest([key, i]), missing)
        new = checkpoint(folder / f"answer-{i}.json", digest([key, i, plan]), missing)
        verify_pair(s, plan, new, teacher, qa)
        check_prompt(plan, dict(id=s["id"], runs=spec["lengths"]["runs"],
                                runs_hash=spec["prompt_hashes"]["runs"]), "runs", 3584)
        charge(costs["teacher"], plan)
        charge(costs["candidate_qa"], new)
        fallback = plan["status"] == "failed"
        if new["id"] != s["id"] or (fallback and new.get("failed_plan") != digest(plan)):
            raise ValueError("Unbound answer")
        call_rows.append(dict(id=s["id"], fallback=fallback, teacher_calls=len(plan["generation_trace"]),
                              qa_calls=len(new["generation_trace"]), control_qa_calls=len(old["generation_trace"])))
        candidate.append(scorer.score(new["answer"], s["reference"], status=new["status"]))
        details.append(dict(id=s["id"], fallback=fallback, control=control[-1],
                            candidate=candidate[-1], qa_failed=new["status"] != "ok"))
    if len(samples) != 18 or sum(control) != 8:
        raise ValueError("Control drift")
    if scored is None:
        return dict(exposed=len(samples), correct=sum(control), control_qa=costs["control_qa"])
    if scored["binding"] != key or scored["phase"] != "score" or len(scored["details"]) != 100:
        raise ValueError("Expected a verified score report")
    by_id = {d["id"]: d for d in details}
    for (s, _, old, exposed), row in zip(rows, scored["details"], strict=True):
        base = scorer.score(old["answer"], s["reference"], status=old["status"])
        expected = by_id[s["id"]]["candidate"] if exposed else base
        if row != dict(id=s["id"], eligible=exposed, control=base, candidate=expected):
            raise ValueError("Paired score mismatch")
    groups = {}
    for fallback in (False, True):
        group = [d for d in details if d["fallback"] == fallback]
        groups["fallback" if fallback else "prepared"] = dict(
            n=len(group), wins=sum(d["candidate"] > d["control"] for d in group),
            losses=sum(d["candidate"] < d["control"] for d in group))
    full = verify_totals(scored, [r[0] for r in rows], call_rows)
    scorer.verify_sources()
    return dict(exposed=paired_accuracy(samples, control, candidate), costs=costs,
                full=full, server_report=digest(scored), tokenizers_replayed=True,
                groups=groups, details=details, diagnostic_only=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--score-report", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.output and not args.score_report:
        parser.error("Archiving requires the final server score report")
    report = json.loads(args.score_report.read_bytes()) if args.score_report else None
    checked = audit(args.root, report)
    if args.output:
        if not args.output.exists():
            with args.output.open("x", encoding="utf8") as f:
                json.dump(checked, f, indent=2, allow_nan=False)
        if checked != json.loads(args.output.read_bytes()):
            raise ValueError("Existing verification differs")
        print(digest(checked))
    else:
        print(json.dumps(checked, indent=2))
