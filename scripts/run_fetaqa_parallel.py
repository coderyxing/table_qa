"""Historical FeTaQA parallel filters. Score both full batches independently."""
import argparse
import json
import os
from pathlib import Path
from scripts.freeze_fetaqa_parallel import freeze, readout, public, study_inputs, read_jsonl
from scripts.run_fresh_validation import (
    FIXTURE, ReplayModel, checkpoint, digest, make_model, model_config_for, verify_qa_adapter,
)
from scripts.verify_fresh_validation import Recorded, equal
from tableqa.clustered import paired_freeform


def run(root, phase, tokenizer):
    policy = json.loads(Path("configs/retained_method_20261123.json").read_bytes())
    manifest = json.loads((root / "fetaqa-parallel-v1.json").read_bytes())
    if (digest(policy) != "521bc81aab70ffcd55b181ad3d8310eab6083cfbc62f4e14a4affabe6b9193f4"
            or digest(manifest) != "2a0e973e0aa47a104c60bd4484d0e0a1f7cd3f8cc32d1cdcd6fe75ee7f6525a9"
            or freeze(root, tokenizer) != {k: manifest[k] for k in ("development", "transfer")}):
        raise ValueError("Changed protocol or prompts")
    folder = root / "parallel-answers-v1"
    model = None
    if phase == "answer":
        import torch
        device = os.environ.get("CUDA_VISIBLE_DEVICES", "")
        if torch.cuda.device_count() != 1 or not device.startswith("GPU-") or "," in device:
            raise ValueError("Expected one UUID-bound GPU")
        folder.mkdir(exist_ok=True)
    reports, expected = {}, set()
    for name, d in (("development", root), ("transfer", root / "transfer-retained")):
        samples, plans, _ = study_inputs(d / "inputs", "fetaqa")
        base = d / "verified-download" if d == root else d
        controls = [z["baseline"] for z in read_jsonl(base / "gpu-fetaqa/predictions.jsonl")]
        candidates = controls.copy()
        for spec in manifest[name]["cases"]:
            i = spec["index"]
            s, plan = public(samples[i]), plans[i]
            path = folder / f"{name}-{i}.json"
            expected.add(path)

            def generate():
                nonlocal model
                if phase != "answer":
                    raise ValueError("Missing archived prediction")
                if model is None:
                    verify_qa_adapter(s, policy)
                    model = make_model(model_config_for(s, "answer", policy))
                return readout(s, plan, spec["branch"], model)

            if phase == "fixture":
                result = readout(s, plan, spec["branch"], ReplayModel([{"answer": FIXTURE["fetaqa"]}]))
            else:
                result = checkpoint(path, digest(["parallel-v1", policy, name, spec]), generate)
            if digest(result["initial_messages"]) != spec["prompt"]:
                raise ValueError("Prompt mismatch")
            if phase == "score":
                if not __debug__:
                    raise RuntimeError("Assertions required")
                reader = Recorded(result["generation_trace"], tokenizer)
                equal(readout(s, plan, spec["branch"], reader), result)
                reader.finished()
            candidates[i] = result
        if phase != "answer":
            reports[name] = paired_freeform(samples, controls, candidates,
                                            repeats=1000 if phase == "score" else 2)
    if phase == "score" and set(folder.glob("*.json")) != expected:
        raise ValueError("Unexpected pilot files")
    return dict(phase=phase, cases=len(expected), scores=reports if phase == "score" else {})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("phase", choices=("fixture", "answer", "score"))
    args = parser.parse_args()
    from transformers import AutoTokenizer
    config = json.loads(Path("configs/retained_method_20261123.json").read_bytes())
    local = Path("runs/hitab-extension-20261117/qa-tokenizer")
    path = (local if args.phase == "fixture" and local.is_dir()
            else config["qa_models"]["fetaqa"]["model"])
    print(json.dumps(run(args.root, args.phase, AutoTokenizer.from_pretrained(path, local_files_only=True))))
