"""Isolated four-type planner with operation-local feedback on ambiguous numbers."""
import re

from .accuracy import repair_feedback
from .accuracy_repair import transform_plan
from .core import ExecutionError, run_plan
from .hitab_pipeline import plan_messages
from .row_abstracts import predict_row_qa, dump as original_dump
from .hitab_serialization import dump as compact_dump


def surface(text):
    """Describe syntax without choosing a scalar, inferring units or using labels."""
    value = text.strip()
    if value.casefold() in {"", "-", "–", "—", "none", "n/a", "n/d"}:
        return "blank_or_marker"
    if re.fullmatch(r"[0-9]+:[0-9]{2}(?:[.:][0-9]+)?", value):
        return "colon_notation"
    if re.fullmatch(r"[0-9]+\s*[-–—]\s*[0-9]+", value):
        return "dash_pair"
    numbers = re.findall(r"[0-9]+(?:[.,][0-9]+)*", value)
    if len(numbers) > 1:
        return "multiple_numbers"
    return "annotated_number" if numbers else "non_numeric_text"


def checked(state, operations, *, evidence):
    try:
        return run_plan(state, operations, dependency=False, evidence=evidence)
    except ExecutionError as exc:
        prefix = "Ambiguous numeric value: "
        index = getattr(exc, "operation_index", None)
        if str(exc).startswith(prefix) and type(index) is int and 0 <= index < len(operations):
            op = operations[index]
            kind = op.get("op")
            col = op.get("column")
            if kind == "group_aggregate":
                columns = {a.get("column") for a in op["aggregations"] if a["fn"] != "count"}
                col = next(iter(columns)) if len(columns) == 1 else None
            if kind in ("sort", "select", "filter", "group_aggregate") and isinstance(col, str) and re.fullmatch(r"c[0-9]+", col):
                literal = str(exc)[len(prefix):]
                if len(literal) >= 2 and literal[0] == literal[-1] and literal[0] in ("'", chr(34)):
                    literal = literal[1:-1]
                exc.numeric_context = dict(block_step=index+1, action=kind, column=col,
                                           form=surface(literal))
                if kind == "filter" and not op.get("numeric_view"):
                    targets = op["value"] if op.get("cmp") in {"in", "not_in"} else [op.get("value")]
                    # The executor parses every filter literal before scanning any cells.
                    if any(prefix + repr(target) == str(exc) for target in targets):
                        exc.invalid_filter_literal = literal
        raise


def feedback(exc):
    result = repair_feedback(exc)
    context = getattr(exc, "numeric_context", None)
    if context:
        result.update(context)
        result["instruction"] = (
            "Revise this failed block. Preserve the raw field and all comparison rows for QA "
            "if a numeric operation is unsafe. Do not sort numbers as text, guess units, "
            "drop invalid rows or repeat the failed numeric operation.")
    return result


def serialize_feedback(payload):
    if "block_step" in payload["repair_feedback"]:
        return compact_dump(payload)
    return original_dump(payload)


def operand_feedback(exc):
    result = feedback(exc)
    literal = getattr(exc, "invalid_filter_literal", None)
    if literal is not None:
        result["invalid_operand"] = "filter_literal"
        if re.fullmatch(r"c[0-9]+", literal):
            result["form"] = "column_id_as_literal"
            result["instruction"] = (
                "Numeric filter values must be constants. Retain both compared columns "
                "and the relevant rows for QA. Never substitute a guessed threshold.")
        else:
            result["instruction"] = (
                "The filter argument failed before any row was read. Use a literal supported "
                "by the question or retain the comparison evidence for QA.")
    return result


def prepare(sample, model, cfg, *, compact=False, distinguish_operands=False):
    if cfg.max_repairs != 1 or cfg.mode != "A4":
        raise ValueError("Expected frozen A4 shared repair budget")
    def transform(public, messages):
        if sample["dataset"] == "hitab":
            return plan_messages(sample, messages)
        return transform_plan(public, messages, "R2")
    return predict_row_qa(sample, model, cfg, checked_block=checked, preparation_only=True,
                          prompt_transform=transform,
                          feedback_builder=operand_feedback if distinguish_operands else feedback,
                          repair_serializer=serialize_feedback if compact else None)
