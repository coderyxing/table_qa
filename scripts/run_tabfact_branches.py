"""Two historical QA inputs derived from a single, failed conjunction. No answer keys."""
import argparse
import json
import os
from pathlib import Path

from scripts.run_fresh_validation import (
    ReplayModel, cfg, checkpoint, digest, make_model, model_config_for, verify_qa_adapter,
)
from scripts.verify_fresh_validation import Recorded, equal
from tableqa.accuracy_repair import qa_messages, repair_feedback
from tableqa.comparison_branches import comparison_view
from tableqa.inference import public
from tableqa.representation import answer_arm, restored_rows


ARMS = ("pair", "prefix")
POLICY_HASH = "521bc81aab70ffcd55b181ad3d8310eab6083cfbc62f4e14a4affabe6b9193f4"
BINDING = "34614df5d2eb76aead6ddf55c2f948b5b5776edcbbbaec3bcca2733ed3074f0d"


def messages(s, plan):
    if s != public(s) or s["dataset"] != "tabfact" or s["id"] != plan["id"]:
        raise ValueError("Expected a public matched TabFact sample")
    view = comparison_view(s["question"], s["table"], plan["operations"])
    if not view or restored_rows(s, plan):
        raise ValueError("Not an empty two-key comparison")
    alternate = view["operations"]
    prefix = alternate[:-2] + [alternate[-1]]
    pair = restored_rows(s, dict(plan, operations=alternate))
    full = restored_rows(s, dict(plan, operations=prefix))
    if view["rows"] != pair or pair != [r for r in full if r["row_id"] in {x["row_id"] for x in pair}]:
        raise ValueError("Row identity changed")
    prompts = {a: qa_messages(s, rows, "template") for a, rows in zip(ARMS, [pair, full])}
    return prompts, view


def readout(record, arm, model):
    s, plan = record["sample"], record["plan"]
    prompts, view = messages(s, plan)
    prompt = prompts[arm]
    if digest(prompt) != record["prompts"][arm] or digest(view) != record["witness"]:
        raise ValueError("Changed plan or witness")
    result = answer_arm(s, plan, {}, "template", model, cfg(),
                        message_builder=lambda *_: prompt, feedback_builder=repair_feedback)
    result.update(study="comparison-branches-v1", view=arm, witness=digest(view))
    return result


def run(root, phase, tok):
    manifest = json.loads((root / "branch-cases.json").read_bytes())
    policy = json.loads(Path("configs/retained_method_20261123.json").read_bytes())
    if not __debug__ or digest(manifest) != BINDING or digest(policy) != POLICY_HASH:
        raise ValueError("Input binding changed or replay assertions disabled")
    if phase not in ("fixture", "answer", "score"):
        raise ValueError("Unexpected phase")
    model = None
    folder = root / "branch-answers-v1"
    if phase == "answer":
        import torch
        device = os.environ.get("CUDA_VISIBLE_DEVICES", "")
        if not device.startswith("GPU-") or "," in device or torch.cuda.device_count() != 1:
            raise ValueError("Require one GPU, bound by UUID")
        folder.mkdir(exist_ok=True)

    expected, details = set(), []
    for k, record in enumerate(manifest["cases"]):
        prompts, _ = messages(record["sample"], record["plan"])
        remaining = 1 - record["plan"]["metrics"]["repairs"]
        if remaining not in (0, 1):
            raise ValueError("Invalid repair budget")
        for arm in ARMS:
            n = len(tok.apply_chat_template(prompts[arm], tokenize=True, add_generation_prompt=True))
            if n != record["tokens"][arm] or not 0 < n <= 3584:
                raise ValueError("Bad token count")
            if phase == "fixture":
                for failures in range(remaining + 1):
                    result = readout(record, arm, ReplayModel([{}] * failures + [{"answer": 0}]))
                    if result["status"] != "ok" or len(result["generation_trace"]) != failures + 1:
                        raise ValueError("Fixture failed")
                continue
            if arm == "prefix" and prompts[arm] == prompts["pair"]:
                details.append(dict(case=k, arm=arm, reuse="pair"))
                continue
            path = folder / f"case-{k}-{arm}.json"
            expected.add(path)

            def generate():
                nonlocal model
                if phase != "answer":
                    raise ValueError("Missing archived output")
                if model is None:
                    verify_qa_adapter(record["sample"], policy)
                    model = make_model(model_config_for(record["sample"], "answer", policy))
                return readout(record, arm, model)

            item = checkpoint(path, digest([BINDING, k, arm]), generate)
            if (item["view"] != arm or item["witness"] != record["witness"]
                    or not 1 <= len(item["generation_trace"]) <= 1 + remaining):
                raise ValueError("Output mismatch")
            backend = Recorded(item["generation_trace"], tok)
            equal(readout(record, arm, backend), item)
            backend.finished()
            details.append(dict(case=k, arm=arm, checksum=digest(item)))
    if phase != "fixture" and set(folder.glob("*.json")) != expected:
        raise ValueError("Extra or missing answers")
    return dict(phase=phase, manifest=BINDING, cases=len(manifest["cases"]), results=details)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("phase", choices=("fixture", "answer", "score"))
    args = parser.parse_args()
    from transformers import AutoTokenizer
    policy = json.loads(Path("configs/retained_method_20261123.json").read_bytes())
    cache = Path("runs/hitab-extension-20261117/qa-tokenizer")
    path = cache if args.phase != "answer" and cache.is_dir() else policy["qa_models"]["tabfact"]["model"]
    print(json.dumps(run(args.root, args.phase, AutoTokenizer.from_pretrained(path, local_files_only=True))))
