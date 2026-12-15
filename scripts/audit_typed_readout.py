"""Post-hoc WikiTQ replay: read a raw source cell from a typed ordering plan."""
import json
from pathlib import Path
import re

from scripts.audit_calendar_order import audit as calendar
from scripts.audit_duration_order import replay
from scripts.run_accuracy_study import score
from scripts.run_failure_readout import load_cases
from tableqa.data import digest, read_jsonl, write_jsonl
from tableqa.duration_order import track_scope
from tableqa.clustered import paired_accuracy


def read_cell(s, plan):
    headers = s["table"]["headers"]
    scope = track_scope(s["question"], headers)
    if scope and scope["field"] == "duration" and plan["status"] == "failed":
        row = replay(s, plan)
        if row and len(row["cells"]) == 1:
            op = json.loads(plan["generation_trace"][0]["response"]["text"])["operations"][-2]
            if op["which"] == scope["which"] and op["column"] == scope["column"]:
                return "duration", row["row_ids"][0], scope["column"]
    match = re.fullmatch(r"(?:what date was|when was) the (first|earliest|last|latest) (?:game|match|event) (?:at|in) (.+)\?", s["question"].casefold())
    if not match:
        return
    ops = plan["operations"]
    if [o["op"] for o in ops] != ["project","filter","sort","select","abstract"]:
        return
    _, filt, order, select, _ = ops
    col = order["column"]
    if (order.get("descending") != (match[1] in {"last","latest"}) or select.get("mode") != "first" or select.get("n") != 1
            or filt.get("cmp") != "eq" or str(filt["value"]).casefold() != match[2]
            or headers[int(col[1:])].casefold() != "date"):
        return
    result = calendar(s,plan)
    if len(result)==3 and len(result[2])==1:
        return "date", result[2][0], col


def audit(root, output):
    cases = load_cases(root/"transfer-retained","wikitq")
    archive = root/"transfer-retained/wikitq"
    samples = [s for s,_,_ in cases]
    original = read_jsonl(archive/"candidate/predictions.jsonl")
    if digest(cases) != json.loads((archive/"report.json").read_bytes())["cases_hash"] or len(cases)!=100:
        raise ValueError("Changed parent cases")
    rows, changes = [], []
    for (s,p,_),pred in zip(cases,original,strict=True):
        if pred["id"] != s["id"]:
            raise ValueError("Prediction mismatch")
        choice = read_cell(s,p)
        if choice:
            kind,r,c = choice
            value = s["table"]["rows"][int(r[1:])][int(c[1:])]
            changes.append(dict(id=s["id"],table=s["table_id"],kind=kind,row=r,column=c,value=value))
            pred = dict(id=s["id"],dataset="wikitq",answer=[value],status="ok",method="typed-readout-v1")
        rows.append(pred)
    output.mkdir(exist_ok=False)
    write_jsonl(output/"samples.jsonl", samples)
    official = Path("runs/chapter3-representation-dev-20261112/raw")
    scores = []
    for name, predictions in (("control",original),("typed",rows)):
        write_jsonl(output/name/"predictions.jsonl",predictions)
        scores.append(score(output,name,samples,official)[2])
    if scores[0] != [x["score"] for x in json.loads((archive/"candidate/official/scores.json").read_bytes())["scores"]]:
        raise ValueError("Control mismatch")
    report = dict(changes=changes,paired=paired_accuracy(samples,*scores),diagnostic_only=True)
    (output/"report.json").write_text(json.dumps(report,indent=2),encoding="utf8")
    return report


if __name__ == "__main__":
    root = Path("runs/literature-development-20261210")
    print(audit(root,root/"typed-order-readout-v1"))
