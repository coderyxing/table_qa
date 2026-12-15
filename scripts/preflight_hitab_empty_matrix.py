"""CPU preflight only. Neither generate model predictions nor score unused HiTab tables."""
from hashlib import sha256
import json
from pathlib import Path

from scripts.build_fresh_validation import keys, selected
from scripts.check_fresh_budget import measure
from scripts.freeze_hitab_axis_support import BINDING, clean, proposals
from scripts.historical_controls import historical
from scripts.retained_tokenizers import load
from scripts.run_fresh_validation import cfg, compare
from scripts.run_hitab_empty_paths import readout
from scripts.verify_fresh_validation import Recorded, equal
from tableqa.data import digest, read_jsonl

ROOT = Path("runs/literature-development-20261210")
CENSUS = "42c912984b6535de44a83d26e47cafe8ee17db84e39b5073ad87cb8334b285b6"
PUBLIC = "dfb8cb356b627fa6376999b3fe600886247ef39898d451b24c93278386d47f6f"
HISTORICAL = "5181b21319e07a2d5ea0ff4e76daf80656896d558ca977d7c6014cb31632a491"
POLICY = "521bc81aab70ffcd55b181ad3d8310eab6083cfbc62f4e14a4affabe6b9193f4"
BUDGET = "1ae65b94ed4d17306c2a710fe01e5ba108c44be6f10db450456c7dc98f00a54f"
CODE = ("scripts/preflight_hitab_empty_matrix.py", "scripts/freeze_hitab_axis_support.py",
        "scripts/run_fresh_validation.py", "scripts/run_hitab_empty_paths.py",
        "tableqa/hitab_axis_support.py", "tableqa/failure_readout.py", "tableqa/hitab_pipeline.py",
        "tableqa/representation.py", "tableqa/core.py", "tableqa/hitab.py")


def route(sample, plan):
    """The decision must precede all answers, including the direct matrix control."""
    if plan.get("status") not in ("prepared", "failed"):
        raise ValueError("Unknown plan status")
    proposal = proposals(clean(sample), plan)
    if proposal is None:
        return None
    messages, proof = proposal
    if not proof["row_support"] or proof["original_rows"] or not proof["added_rows"]:
        raise ValueError("No left-axis witness for an empty result")
    return messages["matrix"], proof


def paired_readout(sample, plan, model, policy):
    """Use the old execution budget and keep a separate control and trigger record."""
    visible = clean(sample)
    decision = route(visible, plan)
    parent = compare(visible, plan, model, policy)
    if decision is None:
        return dict(parent=parent, witness=None, candidate=parent["improved"])
    messages, witness = decision
    if parent["direct"]["initial_messages"] != messages:
        raise ValueError("Matrix representation changed")
    candidate = readout(visible, plan, messages, model)
    candidate.update(study="hitab-empty-matrix-v1", source_view="matrix", witness=witness)
    if len(candidate["generation_trace"]) > 1 + cfg().max_repairs - plan["metrics"]["repairs"]:
        raise ValueError("Repair allowance exceeded")
    return dict(parent=parent, witness=witness, candidate=candidate)


def published_inputs(root):
    census = json.loads((root / "remaining-validation-census.json").read_bytes())
    if digest(census) != CENSUS:
        raise ValueError("Inventory changed")
    spec = census["counts"]["hitab"]
    seen = set()
    for s in read_jsonl(root / "fresh-v1/inputs/hitab/samples.jsonl"):
        seen.update(keys(s))
    rows = []
    for s in selected(root.parent, "hitab", spec):
        if not seen.isdisjoint(keys(s)):
            raise ValueError("Repeated HiTab source")
        seen.update(keys(s))
        rows.append(clean(s))
    if (len(rows) != spec["distinct_tables"] or len(rows) != 85 or digest(rows) != PUBLIC
            or any("reference" in s or "_supervision" in s for s in rows)):
        raise ValueError("Unexpected public cohort")
    return rows


def replay_history(root, policy, qa):
    verified = json.loads((root / "support-verified.json").read_bytes())
    protocol = json.loads((root / "hitab-axis-support-v1.json").read_bytes())
    if digest(protocol) != BINDING or digest(verified) != HISTORICAL:
        raise ValueError("Unrecognized historical trial")
    checked = {}
    for batch, trial in verified["batches"].items():
        samples, plans, _, controls, _ = historical(root, batch, "hitab", policy)
        arm = trial["arms"]["matrix"]
        replacements = controls.copy()
        cases = {rec["index"]: rec for rec in protocol["batches"][batch]}
        touched = []
        for i, (s, plan) in enumerate(zip(samples, plans, strict=True)):
            decision = route(s, plan)
            if decision is None:
                continue
            touched.append(i)
            messages, proof = decision
            rec = cases[i]
            if (digest(plan) != rec["plan"] or rec["witness"] != proof
                    or digest(messages) != rec["prompts"]["matrix"]):
                raise ValueError("New routing differs from frozen pilot")
            path = root / "axis-support-answers-v1" / f"{batch}-{i}-matrix.json"
            raw = json.loads(path.read_bytes())
            saved = raw["result"]
            if (raw["binding"] != digest([BINDING, batch, rec, "matrix"])
                    or raw["checksum"] != digest([raw["binding"], saved])
                    or saved["source_view"] != "matrix" or saved["witness"] != proof):
                raise ValueError("Invalid checkpoint")
            model = Recorded(saved["generation_trace"], qa)
            actual = readout(clean(s), plan, messages, model)
            actual.update(study="axis-support-v1")
            model.finished()
            equal(actual, saved)
            replacements[i] = saved
        if (touched != arm["indices"] or digest(replacements) != arm["result"]
                or arm["paired"]["ci95"][0] <= 0):
            raise ValueError("Historical gate or replay failed")
        checked[batch] = dict(n=len(samples), triggered=touched, recovered=digest(replacements))
    return checked


def preflight(root, policy, teacher, qa):
    if not __debug__ or digest(policy) != POLICY:
        raise ValueError("Expected checked retained configuration")
    checked = replay_history(root, policy, qa)
    rows = published_inputs(root)
    budget = measure(rows, policy, teacher, qa)
    if digest(budget) != BUDGET or budget["summary"]["direct"]["overflow"]:
        raise ValueError("Matrix budget mismatch")
    return dict(phase="cpu_preflight", model_generations=0, outcomes_scored=0, census=CENSUS,
                public=PUBLIC, historical=checked, policy=POLICY, n=len(rows), budget=budget,
                sources={p: sha256(Path(p).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
                         for p in CODE})


if __name__ == "__main__":
    config = json.loads(Path("configs/retained_method_20261123.json").read_bytes())
    result = preflight(ROOT, config, load("teacher"), load("qa"))
    output = ROOT / "hitab-empty-matrix-preflight-v1.json"
    if not output.exists():
        with output.open("x", encoding="utf8") as stream:
            json.dump(result, stream, indent=2, allow_nan=False)
    if json.loads(output.read_bytes()) != result:
        raise ValueError("Changed preflight")
    print(digest(result), result["budget"]["summary"])
