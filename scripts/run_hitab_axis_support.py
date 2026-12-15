"""Matched historical QA over three readouts of an empty HiTab chain."""
import argparse
import json
import os
from pathlib import Path

from scripts.freeze_hitab_axis_support import BINDING, clean, prepare, proposals
from scripts.historical_controls import historical
from scripts.run_fresh_validation import (
    FIXTURE, ReplayModel, checkpoint, digest, make_model, model_config_for, verify_qa_adapter,
)
from scripts.run_hitab_empty_paths import readout
from scripts.verify_fresh_validation import Recorded, equal
from tableqa.clustered import paired_accuracy
from tableqa.hitab_evaluation import OfficialHiTabScorer

ARMS = ("paths", "full_paths", "matrix")


def run(root, phase, tokenizer):
    if phase not in ("fixture", "answer", "score") or not __debug__:
        raise ValueError("Expected fixture, answer or score with checks enabled")
    policy = json.loads(Path("configs/retained_method_20261123.json").read_bytes())
    manifest = json.loads((root / "hitab-axis-support-v1.json").read_bytes())
    if digest(manifest) != BINDING or prepare(root, tokenizer, policy) != manifest:
        raise ValueError("Frozen inputs, tokenizer or routing changed")
    folder = root / "axis-support-answers-v1"
    if phase == "answer":
        import torch
        device = os.environ.get("CUDA_VISIBLE_DEVICES", "")
        if torch.cuda.device_count() != 1 or not device.startswith("GPU-") or "," in device:
            raise ValueError("Expected one UUID-bound GPU")
        folder.mkdir(exist_ok=True)
    model = None
    scorer = OfficialHiTabScorer(root / "inputs/hitab/official")
    batches = {}
    expected = set()

    def score(pred, s):
        if pred["id"] != s["id"] or pred["dataset"] != "hitab":
            raise ValueError("Prediction mismatch")
        return scorer.score(pred["answer"], s["reference"], status=pred["status"])

    for batch, specs in manifest["batches"].items():
        samples, plans, _, controls, report = historical(root, batch, "hitab", policy)
        control = [score(c, s) for c, s in zip(controls, samples, strict=True)]
        if sum(control) != report["scores"]["candidate_correct"]:
            raise ValueError("Wrong parent score")
        scores = {arm: control.copy() for arm in ARMS}
        details = []
        for spec in specs:
            i = spec["index"]
            s, p = clean(samples[i]), plans[i]
            prompts, witness = proposals(s, p)
            if witness != spec["witness"] or set(prompts) != set(ARMS):
                raise ValueError("Unexpected source")
            row = dict(index=i, id=s["id"], control=control[i], arms={})
            for arm in ARMS:
                messages = prompts[arm]
                path = folder / f"{batch}-{i}-{arm}.json"
                expected.add(path)
                if digest(messages) != spec["prompts"][arm]:
                    raise ValueError("Prompt drift")
                if phase == "fixture":
                    for n in range(spec["remaining"] + 1):
                        fake = ReplayModel([{}]*n + [{"answer": FIXTURE["hitab"]}])
                        result = readout(s, p, messages, fake)
                        if (result["status"] != "ok" or result["initial_messages"] != messages
                                or len(result["generation_trace"]) != n + 1):
                            raise ValueError("Unexpected simulated path")
                    continue

                def generate():
                    nonlocal model
                    if phase != "answer":
                        raise ValueError("Cannot generate during offline scoring")
                    if model is None:
                        verify_qa_adapter(s, policy)
                        model = make_model(model_config_for(s, "answer", policy))
                    result = readout(s, p, messages, model)
                    result.update(study="axis-support-v1", source_view=arm, witness=witness)
                    return result

                result = checkpoint(path, digest([BINDING, batch, spec, arm]), generate)
                if (result["source_view"] != arm or result["witness"] != witness
                        or result["initial_messages"] != messages
                        or result["study"] != "axis-support-v1"):
                    raise ValueError("Mismatched view")
                trace = result["generation_trace"]
                if not 1 <= len(trace) <= spec["remaining"] + 1:
                    raise ValueError("Repair budget mismatch")
                reader = Recorded(trace, tokenizer)
                rebuilt = readout(s, p, messages, reader)
                rebuilt.update(study="axis-support-v1")
                equal(rebuilt, result)
                reader.finished()
                if phase == "score":
                    value = score(result, samples[i])
                    scores[arm][i] = value
                    row["arms"][arm] = dict(score=value, calls=len(trace),
                                            status=result["status"], result_hash=digest(result))
            details.append(row)
        if phase == "score":
            pairs = {arm: paired_accuracy(samples, control, scores[arm]) for arm in ARMS}
            for arm in ("matrix", "full_paths"):
                pairs[f"paths_minus_{arm}"] = paired_accuracy(samples, scores[arm], scores["paths"])
            batches[batch] = dict(paired=pairs, details=details)
    if phase != "fixture" and set(folder.glob("*.json")) != expected:
        raise ValueError("Incomplete or unexpected files")
    scorer.verify_sources()
    return dict(binding=BINDING, phase=phase, checkpoints=len(expected), batches=batches)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("phase", choices=["fixture", "answer", "score"])
    args = parser.parse_args()
    from transformers import AutoTokenizer
    config = json.loads(Path("configs/retained_method_20261123.json").read_bytes())
    cache = Path("runs/hitab-extension-20261117/qa-tokenizer")
    path = cache if args.phase != "answer" and cache.is_dir() else config["qa_models"]["hitab"]["model"]
    print(json.dumps(run(args.root, args.phase, AutoTokenizer.from_pretrained(path, local_files_only=True))))
