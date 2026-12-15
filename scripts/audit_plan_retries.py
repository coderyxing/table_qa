"""Audit retries in historical planning logs, without reading reference answers."""
from collections import Counter
import json
from pathlib import Path

from tableqa.data import digest, read_jsonl


def operations(call):
    response = call.get("response")
    if not response:
        return None
    try:
        obj = json.loads(response["text"])
    except ValueError:
        return None
    if isinstance(obj, dict) and isinstance(obj.get("operations"), list):
        return obj["operations"]


def inspect(plans):
    details = []
    for plan in plans:
        trace = plan["generation_trace"]
        retries = 0
        for first, second in zip(trace, trace[1:]):
            if first["accepted"] or first["phase"] != "plan" or second["phase"] != "plan":
                continue
            feedback = json.loads(second["messages"][1]["content"]).get("repair_feedback")
            if not feedback:
                raise ValueError("Missing repair feedback")
            retries += 1
            a, b = operations(first), operations(second)
            details.append(dict(id=plan["id"], first_error=first["error"],
                                numeric=str(first["error"]).startswith("Ambiguous numeric value:"),
                                same_operations=a is not None and digest(a)==digest(b),
                                comparable=a is not None and b is not None,
                                same_error=first["error"] == second["error"],
                                retry_accepted=second["accepted"], prepared=plan["status"]=="prepared"))
        if retries != plan["metrics"]["repairs"]:
            raise ValueError((plan["id"], retries, plan["metrics"]["repairs"]))
    def summarize(rows):
        return dict(n=len(rows), **{k:sum(int(r[k]) for r in rows) for k in
                    ("comparable","same_operations","same_error","retry_accepted","prepared")})
    return dict(n=len(plans), source=digest(plans), all=summarize(details),
                numeric=summarize([r for r in details if r["numeric"]]), details=details)


if __name__ == "__main__":
    root = Path("runs/literature-development-20261210")
    sources = {ds:read_jsonl(root / "transfer-retained/inputs" / ds / "preparations.jsonl")
               for ds in ("wikitq","hitab","tabfact","fetaqa")}
    sources["wikitq_dev"] = [row["baseline"] for row in read_jsonl(
        root / "wiki-retry-20261211/verified-download/result/teacher-plans.jsonl")]
    report = {ds:inspect(rows) for ds,rows in sources.items()}
    for ds, item in report.items():
        print(ds, item["all"],item["numeric"])
    with (root / "historical-plan-retries.json").open("x", encoding="utf8") as stream:
        json.dump(report,stream,indent=2)
