"""Optional HiTab first-turn budget routing. Never alters the executor's table."""
from .accuracy import repair_feedback
from .hitab_serialization import dump as compact_dump
from .row_abstracts import dump as original_dump
from .data import digest
from .hitab_grid_refs import RUN_SCHEMA, encode_runs
from .hitab_pipeline import identity, plan_messages
from .row_abstracts import predict_row_qa


def choose(messages, count, limit):
    size = count(messages)
    decision = dict(route="original", original=size, limit=limit)
    if size <= limit:
        return messages, decision
    try:
        packed = encode_runs(messages)
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        decision.update(route="unsupported", reason=type(exc).__name__)
        return messages, decision
    decision["packed"] = count(packed)
    if decision["packed"] > limit:
        decision["route"] = "both_overflow"
        return messages, decision
    decision["route"] = "runs"
    return packed, decision


def prepare(sample, model, cfg, tokenizer, limit=3584):
    if sample["dataset"] != "hitab":
        raise ValueError("HiTab planner only")
    def count(messages):
        return len(tokenizer.apply_chat_template(messages, tokenize=True, add_generation_prompt=True))

    decisions = []
    def prompt(_, messages):
        initial = plan_messages(sample, messages)
        if decisions:
            return initial
        chosen, decision = choose(initial, count, limit)
        decision["prompt_hash"] = digest(chosen)
        decisions.append(decision)
        return chosen

    def serialize(payload):
        if payload.get("structure_encoding") == RUN_SCHEMA:
            return compact_dump(payload)
        return original_dump(payload)

    result = predict_row_qa(sample, model, cfg, preparation_only=True,
                            prompt_transform=prompt, feedback_builder=repair_feedback,
                            repair_serializer=serialize)
    result.update(method="hitab-initial-axis-runs-v2",
                  method_hash=digest([identity(cfg), RUN_SCHEMA, limit, "compact-runs-repair"]),
                  first_turn=decisions[0] if decisions else None)
    return result
