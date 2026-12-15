"""Rebuild complete historical controls, including the original failure recovery."""
import json

from scripts.run_literature_development import study_inputs
from tableqa.data import digest, read_jsonl


BINDINGS = {
    ("hitab", "development"): "ed4584ca285ad59ec8a8e5b8cca54c27d6ee2229238f85ff2646790a41b12965",
    ("hitab", "transfer"): "316f69815a1b38c29cdd41b5383ef8856b132c62e3d493e063abba637535f65f",
    ("fetaqa", "development"): "d80d1fb92e64cfaf3393f22852f41f4763536d6f800a13447aebe18f4fdd46a8",
    ("fetaqa", "transfer"): "dc54cf634307f6592b16b71cf9d7ba1898443aca6fc2447146a17f8d1355b67b",
}


def historical(root, batch, dataset, policy):
    if dataset not in {"hitab", "fetaqa"} or batch not in {"development", "transfer"}:
        raise ValueError("Unsupported cohort")
    development = batch == "development"
    d = root if development else root / "transfer-retained"
    samples, plans, _ = study_inputs(d / "inputs", dataset)
    base = d / "verified-download" if development else d
    previous = read_jsonl(base / ("gpu-" + dataset) / "predictions.jsonl")
    originals = [rec["baseline"] for rec in previous]
    archive = (d / "matrix-recovery-archive" if development else d) / dataset
    report = json.loads((archive / "report.json").read_bytes())
    rows = read_jsonl(archive / "responses.jsonl")
    cases = list(zip(samples, plans, originals, strict=True))
    recovered = {r["result"]["id"]: r["result"] for r in rows}
    if (len(cases) != 100 or report["n"] != len(cases) or report["dataset"] != dataset
            or report["adapter"] != policy["qa_adapter_hashes"][dataset]
            or digest(cases) != report["cases_hash"] or len(recovered) != len(rows)
            or report["attempted"] != len(rows) or report.get("trigger", "failed") != "failed"):
        raise ValueError("Archive binding mismatch")
    controls = []
    for s, p, old in cases:
        if (s["id"] != p["id"] or s["id"] != old["id"] or old["dataset"] != dataset
                or p["status"] not in {"failed", "prepared"}
                or old["common_preparation_hash"] != digest(p)):
            raise ValueError("Historical plan mismatch")
        if p["status"] == "failed":
            old = recovered.pop(s["id"])
            if old["failed_plan"] != digest(p) or old["dataset"] != dataset:
                raise ValueError("Recovery mismatches plan")
        controls.append(old)
    if recovered:
        raise ValueError("Unexpected recovery")
    if digest([samples, plans, originals, controls, report]) != BINDINGS[dataset, batch]:
        raise ValueError("Frozen controls changed")
    return samples, plans, originals, controls, report
