"""QA-only historical pilot, matched left paths with and without ancestor rows."""
import argparse
import json
import os
from pathlib import Path

from scripts.freeze_hitab_empty_paths import freeze, study_inputs, paired_messages
from scripts.run_fresh_validation import (
    FIXTURE, ReplayModel, answer_arm, cfg, checkpoint, digest, make_model,
    model_config_for, verify_qa_adapter,
)
from scripts.verify_fresh_validation import Recorded, equal
from tableqa.accuracy import repair_feedback
from tableqa.hitab_evaluation import OfficialHiTabScorer


def readout(sample, plan, messages, model):
    return answer_arm(sample, plan, {}, "table", model, cfg(),
                      message_builder=lambda *_: messages, feedback_builder=repair_feedback)


def run(root, phase, tokenizer):
    policy = json.loads(Path("configs/retained_method_20261123.json").read_bytes())
    manifest = json.loads((root / "hitab-empty-paths-v1.json").read_bytes())
    if (digest(policy) != "521bc81aab70ffcd55b181ad3d8310eab6083cfbc62f4e14a4affabe6b9193f4"
            or digest(manifest) != "451e0303b0ef0a9658ab0ad5d171f25cbacc782673cb2782449291ec94fa1b8c"
            or freeze(root, tokenizer) != {k: manifest[k] for k in ("development", "transfer")}):
        raise ValueError("Changed protocol or prompts")
    folder = root / "empty-path-answers-v1"
    model = None
    if phase == "answer":
        import torch
        device = os.environ.get("CUDA_VISIBLE_DEVICES", "")
        if torch.cuda.device_count() != 1 or not device.startswith("GPU-") or "," in device:
            raise ValueError("Expected one UUID-bound GPU")
        folder.mkdir(exist_ok=True)
    scorer = OfficialHiTabScorer(root / "inputs/hitab/official")
    expected, details = set(), []
    for name, d in (("development", root), ("transfer", root / "transfer-retained")):
        samples, plans, _ = study_inputs(d / "inputs", "hitab")
        for spec in manifest[name]["rows"]:
            i = spec["index"]
            s, plan = samples[i], plans[i]
            prompts, _ = paired_messages(s, plan)
            row = dict(batch=name, index=i, control=spec["correct"])
            for arm, messages in prompts.items():
                if digest(messages) != spec["prompts"][arm]:
                    raise ValueError("Public-only prompt mismatch")
                if phase == "fixture":
                    for failures in (0, 1):
                        fake = ReplayModel([{}] * failures + [{"answer": FIXTURE["hitab"]}])
                        result = readout(s, plan, messages, fake)
                        if (result["status"] != "ok" or result["initial_messages"] != messages
                                or len(result["generation_trace"]) != failures + 1):
                            raise ValueError("Unexpected simulated call")
                    continue
                path = folder / f"{name}-{i}-{arm}.json"
                expected.add(path)
                def generate():
                    nonlocal model
                    if phase != "answer":
                        raise ValueError("Missing archived prediction")
                    if model is None:
                        verify_qa_adapter(s, policy)
                        model = make_model(model_config_for(s, "answer", policy))
                    return readout(s, plan, messages, model)
                result = checkpoint(path, digest(["empty-path-v1", policy, name, spec, arm]), generate)
                if phase == "score":
                    if not __debug__:
                        raise RuntimeError("Assertions required for replay")
                    trace = result["generation_trace"]
                    reader = Recorded(trace, tokenizer)
                    equal(readout(s, plan, messages, reader), result)
                    reader.finished()
                    row[arm] = scorer.score(result["answer"], s["reference"], status=result["status"])
                    row[arm + "_calls"] = len(trace)
            details.append(row)
    if phase == "score" and set(folder.glob("*.json")) != expected:
        raise ValueError("Unexpected pilot files")
    return dict(phase=phase, cases=len(details), details=details if phase == "score" else [])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("phase", choices=("fixture", "answer", "score"))
    args = parser.parse_args()
    from transformers import AutoTokenizer
    config = json.loads(Path("configs/retained_method_20261123.json").read_bytes())
    path = ("runs/hitab-extension-20261117/qa-tokenizer" if args.phase == "fixture"
            else config["qa_models"]["hitab"]["model"])
    print(json.dumps(run(args.root, args.phase, AutoTokenizer.from_pretrained(path, local_files_only=True))))
