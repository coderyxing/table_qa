"""Compare FeTaQA bootstrap reports across Python runtimes without rounding saved data."""
import math


def same_freeform_report(local, server, path=()):
    """Allow only finite metric roundoff. All other fields and types must agree."""
    if type(local) is not type(server):
        return False
    if isinstance(local, dict):
        return local.keys() == server.keys() and all(
            same_freeform_report(value, server[key], path + (key,))
            for key, value in local.items()
        )
    if isinstance(local, list):
        return len(local) == len(server) and all(
            same_freeform_report(a, b, path) for a, b in zip(local, server, strict=True)
        )
    if isinstance(local, float):
        if not math.isfinite(local) or not math.isfinite(server):
            return False
        if (len(path) >= 3 and path[-3] == "metrics"
                and path[-2] in ("sacrebleu", "rouge1_f1", "rouge2_f1", "rougeL_f1")
                and path[-1] in ("a", "b", "difference_b_minus_a", "ci95")):
            return abs(local - server) <= 1e-12
    return local == server
