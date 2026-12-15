"""Freeze public comparison readouts, then locally verify and score the full two cohorts."""
import argparse
import json
from pathlib import Path

from scripts.audit_tabfact_recovery import ROOT, RUN, SOURCE, verify as verify_dev
from scripts.run_failure_readout import load_cases
from scripts.run_tabfact_branches import ARMS, BINDING, messages, run
from scripts.verify_transfer import verify as verify_transfer
from tableqa.accuracy_repair import qa_messages
from tableqa.clustered import paired_accuracy
from tableqa.comparison_branches import comparison_view
from tableqa.data import digest, read_jsonl
from tableqa.evaluation import diagnostic_score
from tableqa.inference import public

BATCHES = {
    "development": "c88db415d01459ecf908fcce52f627c9b97f9f03a1e14917f03e84e768b2be96",
    "transfer": "3bd4fff29c8358f8e9727e067b6a18601585919cfab0a27b9fbc554ebbf48392",
}


def inputs(batch):
    if batch == "development":
        archive = ROOT / "matrix-recovery-archive"
        identity = verify_dev(ROOT / "tabfact-recovery-extension", archive)
        if identity["responses_hash"] != "3b0520e9a3971dda25c53d9e3d1dbd1bad61f68e681dcb89ffda8cf1e979751f":
            raise ValueError("Recovery outputs changed")
        cases = list(zip(read_jsonl(SOURCE / "evaluation-samples.jsonl"),
                         read_jsonl(SOURCE / "fixed-preparations.jsonl"),
                         read_jsonl(RUN / "pipeline/tabfact/development/selected/predictions.jsonl"),
                         strict=True))
        files = [archive / "tabfact", archive / "extra/result"]
    else:
        path = ROOT / "transfer-retained"
        verify_transfer(path, "tabfact")
        cases = load_cases(path, "tabfact")
        files = [path / "tabfact"]
    if len(cases) != 100 or digest(cases) != BATCHES[batch]:
        raise ValueError("Historical cohort drift")
    corrections = {}
    for folder in files:
        for item in read_jsonl(folder / "responses.jsonl"):
            result = item["result"]
            if result["id"] in corrections:
                raise ValueError("Duplicate recovery")
            corrections[result["id"]] = result
    if {s["id"] for s, p, _ in cases if p["status"] == "failed"} != set(corrections):
        raise ValueError("Parent recovery mismatch")
    return cases, [corrections.get(s["id"], b) for s, p, b in cases]


def prepare(tokenizer, cohorts):
    records = []
    origins = {}
    for batch, (cases, control) in cohorts.items():
        origins[batch] = digest([cases, control])
        for i, (s, plan, old) in enumerate(cases):
            if s["split"] != "validation" or s["id"] != old["id"] or s["id"] != plan["id"]:
                raise ValueError("Unmatched row")
            if plan["status"] != "prepared":
                continue
            s = public(s)
            slim = {k: plan[k] for k in ["id", "dataset", "status", "operations", "metrics", "failure"]}
            if not comparison_view(s["question"], s["table"], slim["operations"]):
                continue
            if old != control[i] or old["initial_messages"] != qa_messages(s, [], "template"):
                raise ValueError("Unexpected baseline input")
            prompts, view = messages(s, slim)
            sizes = {a: len(tokenizer.apply_chat_template(m, tokenize=True, add_generation_prompt=True))
                     for a, m in prompts.items()}
            if max(sizes.values()) > 3584:
                raise ValueError("Frozen QA budget exceeded")
            for p in prompts.values():
                if p[0] != old["initial_messages"][0]:
                    raise ValueError("Changed QA instructions")
            records.append(dict(batch=batch, index=i, sample=s, plan=slim, parent=digest(plan),
                                witness=digest(view), tokens=sizes,
                                prompts={a: digest(m) for a, m in prompts.items()}))
    return dict(origins=origins, cases=records)


def score(root, manifest, cohorts, tokenizer):
    if run(root, "score", tokenizer) != json.loads((root / "server-score.json").read_bytes()):
        raise ValueError("Local replay mismatch")
    batches = {}
    for batch, (cases, control) in cohorts.items():
        samples = [s for s, _, _ in cases]
        base = [diagnostic_score(b, s) for s, b in zip(samples, control, strict=True)]
        scores = {a: base.copy() for a in ARMS}
        details = []
        for k, rec in enumerate(manifest["cases"]):
            if rec["batch"] != batch:
                continue
            i = rec["index"]
            sample, plan, _ = cases[i]
            if public(sample) != rec["sample"] or digest(plan) != rec["parent"]:
                raise ValueError("Mismatched source")
            row = dict(index=i, baseline=base[i])
            for arm in ARMS:
                reuse = arm == "prefix" and rec["prompts"][arm] == rec["prompts"]["pair"]
                saved_arm = "pair" if reuse else arm
                path = root / "branch-answers-v1" / f"case-{k}-{saved_arm}.json"
                out = json.loads(path.read_bytes())["result"]
                if out["id"] != sample["id"] or out["common_preparation_hash"] != digest(rec["plan"]):
                    raise ValueError("Mismatched outcome")
                scores[arm][i] = diagnostic_score(out, sample)
                row[arm] = dict(correct=scores[arm][i], status=out["status"],
                                calls=0 if reuse else len(out["generation_trace"]),
                                reuse=reuse, sha=digest(out))
            details.append(row)
        paired = {a: paired_accuracy(samples, base, scores[a]) for a in ARMS}
        paired["pair_minus_prefix"] = paired_accuracy(samples, scores["prefix"], scores["pair"])
        batches[batch] = dict(details=details, paired=paired)
    return dict(binding=BINDING, batches=batches)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("freeze", "score"))
    args = parser.parse_args()
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained("runs/hitab-extension-20261117/qa-tokenizer", local_files_only=True)
    root = ROOT / "tabfact-comparison-branches-v1"
    cohorts = {batch: inputs(batch) for batch in BATCHES}
    manifest = prepare(tok, cohorts)
    if digest(manifest) != BINDING:
        raise ValueError(f"Unfrozen manifest {digest(manifest)}")
    path = root / "branch-cases.json"
    if args.phase == "freeze":
        root.mkdir(exist_ok=True)
        if not path.exists():
            with path.open("x", encoding="utf8") as f:
                json.dump(manifest, f, ensure_ascii=False, allow_nan=False)
    if json.loads(path.read_bytes()) != manifest:
        raise ValueError("Saved bundle mismatch")
    if args.phase == "score":
        report = score(root, manifest, cohorts, tok)
        output = root / "verified.json"
        if not output.exists():
            with output.open("x", encoding="utf8") as f:
                json.dump(report, f, indent=2, allow_nan=False)
        if report != json.loads(output.read_bytes()):
            raise ValueError("Stale report")
        print(digest(report))
    else:
        print(run(root, "fixture", tok))


if __name__ == "__main__":
    main()
