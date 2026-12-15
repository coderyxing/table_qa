"""Frozen, single-device comparison. Each JSON checkpoint covers exactly one sample."""
import argparse
import json
import os
from pathlib import Path

from scripts.run_literature_development import (
    DATASETS, FIXTURE, PLAN_FIXTURE, ReplayModel, answer_selected, cfg, digest,
    make_model, model_config_for, prepare_selected, read_jsonl, verify_qa_adapter,
)
from tableqa.failure_readout import matrix_messages, recover
from tableqa.representation import answer_arm


def compare(s, plan, model, policy):
    if plan["id"] != s["id"] or plan["dataset"] != s["dataset"]:
        raise ValueError("Mismatched plan")
    original = answer_selected(s, plan, model, cfg(), policy)
    whole = prepare_selected(s, ReplayModel([PLAN_FIXTURE]), cfg(), policy)
    direct = answer_arm(s, whole, {}, "table", model, cfg(),
                        message_builder=lambda _, rows, arm: matrix_messages(s, rows))
    direct["study"] = "direct-matrix-no-teacher"
    if plan["status"] == "failed":
        improved = recover(s, plan, model, cfg())
    elif plan["status"] == "prepared":
        improved = original
    else:
        raise ValueError("Unexpected preparation status")
    return dict(original=original, direct=direct, improved=improved)


def checkpoint(path, binding, generate):
    if not path.exists():
        result = generate()
        record = dict(binding=binding, result=result, checksum=digest([binding, result]))
        tmp = path.with_suffix(".tmp")
        with tmp.open("w", encoding="utf8") as f:
            json.dump(record, f, ensure_ascii=False, allow_nan=False)
            f.flush()
            os.fsync(f.fileno())
        tmp.replace(path)
    record = json.loads(path.read_text(encoding="utf8"))
    if record["binding"] != binding or record["checksum"] != digest([binding, record["result"]]):
        raise ValueError(f"Changed checkpoint {path}")
    return record["result"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("phase", choices=("plan", "answer", "fixture"))
    parser.add_argument("dataset", choices=DATASETS)
    args = parser.parse_args()
    ds = args.dataset
    inputs = args.root / "inputs"
    samples = read_jsonl(inputs / ds / "samples.jsonl")
    if digest(samples) != json.loads((inputs / "bindings.json").read_text())[ds]:
        raise ValueError("Input hash mismatch")
    policy = json.loads(Path("configs/retained_method_20261123.json").read_text(encoding="utf8"))
    folder = args.root / "results" / ds
    model = None
    if args.phase != "fixture":
        import torch
        if torch.cuda.device_count() != 1 or not os.environ.get("CUDA_VISIBLE_DEVICES","").startswith("GPU-"):
            raise ValueError("Require single UUID-bound GPU")
        verify_qa_adapter(samples[0], policy)
        folder.mkdir(parents=True, exist_ok=True)
    for i, s in enumerate(samples):
        if s["dataset"] != ds or s["split"] != "validation":
            raise ValueError("Unexpected sample")
        if args.phase == "fixture":
            p = prepare_selected(s, ReplayModel([PLAN_FIXTURE]), cfg(), policy)
            result = compare(s, p, ReplayModel([{"answer": FIXTURE[ds]}] * 4), policy)
            if any(r["id"] != s["id"] or r["status"] != "ok" for r in result.values()):
                raise ValueError("Fixture mismatch")
            continue
        def backend():
            nonlocal model
            if model is None:
                phase = "prepare" if args.phase == "plan" else "answer"
                model = make_model(model_config_for(s, phase, policy))
            return model
        key = digest([s, policy, "fresh-v1"])
        path = folder / f"plan-{i}.json"
        if args.phase == "answer" and not path.exists():
            raise ValueError("Incomplete plans")
        p = checkpoint(path, key, lambda: prepare_selected(s, backend(), cfg(), policy))
        if args.phase == "answer":
            checkpoint(folder / f"answer-{i}.json", digest([key, p]),
                       lambda: compare(s, p, backend(), policy))
    print(ds, args.phase, len(samples))


if __name__ == "__main__":
    main()
