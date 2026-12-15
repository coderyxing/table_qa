"""Separate retry execution, original QA and fallback outcomes on retained records."""
import json
from pathlib import Path

from scripts.run_failure_readout import load_cases, DATASETS
from scripts.run_fresh_validation import ReplayModel, cfg, PLAN_FIXTURE
from tableqa.numeric_feedback import prepare
from tableqa.data import read_jsonl, digest
from tableqa.hitab_evaluation import OfficialHiTabScorer
from tableqa.evaluation import diagnostic_score


def audit(root, ds):
    source = root/"transfer-retained"
    cases = load_cases(source, ds)
    archive = source/ds
    report = json.loads((archive/"report.json").read_bytes())
    recoveries = {r["result"]["id"]:r["result"] for r in read_jsonl(archive/"responses.jsonl")}
    if digest(cases) != report["cases_hash"] or len(recoveries) != report["attempted"]:
        raise ValueError("Unbound recovery archive")
    if ds == "hitab":
        scorer = OfficialHiTabScorer(root/"inputs/hitab/official")
    if ds == "wikitq":
        official = [json.loads((archive/arm/"official/scores.json").read_bytes())["scores"]
                    for arm in ("baseline","candidate")]
    rows = []
    totals = [0,0]
    for i,(sample,plan,base) in enumerate(cases):
        uid = sample["id"]
        improved = recoveries.get(uid,base)
        if (plan["status"]=="failed") != (uid in recoveries):
            raise ValueError("Invalid fallback")
        if uid in recoveries and improved["failed_plan"] != digest(plan):
            raise ValueError("Plan mismatch")
        values = []
        for j,pred in enumerate((base,improved)):
            if ds == "wikitq":
                record = official[j][i]
                if record["id"] != uid or record["status"] != pred["status"]:
                    raise ValueError("Wrong official score")
                value = record["score"]
            elif ds == "hitab":
                value = scorer.score(pred["answer"],sample["reference"],status=pred["status"])
            elif ds == "tabfact":
                value = diagnostic_score(pred,sample)
            else:
                value = None
            values.append(value)
            if value is not None:
                totals[j] += value
        first = plan["generation_trace"][0]
        if not plan["metrics"]["repairs"] or not str(first["error"]).startswith("Ambiguous numeric value:"):
            continue
        test = prepare(sample,ReplayModel([first["response"]["text"],PLAN_FIXTURE]),
                       cfg(),compact=True,distinguish_operands=True)
        start, retry = test["generation_trace"]
        if start["error"] != first["error"]:
            raise ValueError("Unreproduced failure")
        context = json.loads(retry["messages"][1]["content"])["repair_feedback"]
        rows.append(dict(id=uid, prepared=plan["status"]=="prepared",
                         operand=context.get("invalid_operand","cell"), form=context["form"],
                         original=values[0], improved=values[1], answer=improved["answer"],
                         qa_ok=improved["status"]=="ok"))
    if ds!="fetaqa" and totals != [report["scores"][a+"_correct"] for a in ("baseline","candidate")]:
        raise ValueError("Scores changed")
    return rows


if __name__=="__main__":
    root = Path("runs/literature-development-20261210")
    out = {ds:audit(root,ds) for ds in DATASETS}
    for ds,rows in out.items():
        print(ds,len(rows),sum(r["prepared"] for r in rows),
              [sum(r[k] for r in rows) for k in ("original","improved")] if ds!="fetaqa" else "freeform",
              [r["form"] for r in rows if r["operand"]=="filter_literal"])
    with (root/"numeric-retry-outcomes.json").open("x", encoding="utf8") as f:
        json.dump(out,f,indent=2)
