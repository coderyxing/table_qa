"""Score a deterministic coverage probe on pre-partitioned internal WikiTQ tables.

Freeze the public hypotheses and their metamorphic checks before loading the
official evaluator. Neither model labels nor table IDs are available to probe().
"""
import argparse
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.run_accuracy_study import score
from tableqa.data import adapt, digest, table_fingerprint, write_jsonl
from tableqa.wiki_condition_probe import probe

ROOT = Path("runs/literature-development-20261210")
OFFICIAL = Path("runs/chapter3-representation-dev-20261112/raw")
SOURCE = Path("runs/chapter3-accuracy-20261112/wikitq-complete")
FOLDS = "a37bf215e757b7d65bd0716f2761998a9f0eed66ac16480490f0f68b16e9e0c3"
CODE = ("tableqa/count_binding.py", "tableqa/count_denotation.py", "tableqa/wiki_condition_probe.py",
        "tableqa/operation_language.py", "tableqa/core.py", "scripts/audit_wikitq_conditions.py")


def internal():
    manifest = json.loads((ROOT / "wiki-internal-folds-screened-v1.json").read_bytes())
    if digest(manifest) != FOLDS:
        raise ValueError("Changed internal folds")
    loaded = {}
    for s in adapt("wikitq", SOURCE / "data/random-split-1-train.tsv", "train", SOURCE):
        if s["id"] in loaded or s["split"] != "train":
            raise ValueError("Unexpected source stream")
        loaded[s["id"]] = s
    samples, seen, tables = [], set(), set()
    for fold, groups in enumerate(manifest["folds"]):
        k = 0
        for g in groups:
            if g["table"] in tables:
                raise ValueError("Cross-fold table")
            tables.add(g["table"])
            for uid in g["ids"]:
                s = loaded[uid]
                if uid in seen or table_fingerprint(s["table"]) != g["table"]:
                    raise ValueError("Source fingerprint mismatch")
                seen.add(uid)
                k += 1
                samples.append((fold, s))
        if k != 232:
            raise ValueError("Partial fold")
    if len(samples) != 1160 or len(tables) != 179:
        raise ValueError("Internal coverage drift")
    return samples


def stress(question, table, hypothesis):
    """Two permutation checks plus a deliberate change of the target proposition."""
    kind, value = hypothesis["kind"], hypothesis["value"]
    def expect(t, new):
        out = probe(question, t)
        return bool(out and out["kind"] == kind and out["value"] == new)

    cols = dict(headers=table["headers"][::-1], rows=[row[::-1] for row in table["rows"]])
    result = {"reverse_columns": expect(cols, value)}
    changed = deepcopy(table)
    w = hypothesis["witness"]
    if kind == "neighbor":
        # Reordering unrelated rows must not change the selected neighbor.
        keep = {int(r[1:]) for r in w["anchors"] + w["selected"]}
        rest = [i for i in range(len(table["rows"])) if i not in keep]
        for i, j in zip(rest, reversed(rest), strict=True):
            changed["rows"][i] = table["rows"][j]
        result["reverse_other_rows"] = expect(changed, value)
    else:
        result["reverse_rows"] = expect(dict(table, rows=table["rows"][::-1]), value)
    changed = deepcopy(table)
    marker = "Synthetic audit name"
    if kind == "count":
        new = changed["rows"][int(w["inputs"][0][1:])].copy()
        new[int(hypothesis["subject"][1:])] = marker
        changed["rows"].append(new)
        result["new_matching_member"] = expect(changed, str(int(value) + 1))
    elif kind == "extreme":
        pos = int(w["selected"][0][1:])
        col = int(w["checked_column"][1:])
        other = next(i for i in range(len(table["rows"])) if i != pos)
        a, b = changed["rows"][pos], changed["rows"][other]
        a[col], b[col] = b[col], a[col]
        new_value = str(b[int(w["field"][1:])])
        result["move_extreme"] = expect(changed, new_value)
        out = probe(question, changed)
        result["winner_moves"] = bool(out and out["witness"]["selected"] == [f"r{other}"])
    else:
        changed["rows"][int(w["selected"][0][1:])][int(w["field"][1:])] = marker
        result["change_answer_cell"] = expect(changed, marker)
    return result


def freeze(samples):
    records = []
    for fold, s in samples:
        h = probe(s["question"], s["table"])
        records.append(dict(id=s["id"], fold=fold,
                            public=digest([s["question"], s["table"]]),
                            hypothesis=h, stress=stress(s["question"], s["table"], h) if h else {}))
    return dict(folds=FOLDS, sources={k: sha256(Path(k).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
                                    for k in CODE}, records=records)


def evaluate(samples, manifest):
    groups, rows, predictions = {}, [], []
    for (fold, s), row in zip(samples, manifest["records"], strict=True):
        if (s["id"] != row["id"] or fold != row["fold"]
                or row["public"] != digest([s["question"], s["table"]])):
            raise ValueError("Different inputs")
        h = row["hypothesis"]
        predictions.append(dict(id=s["id"], dataset="wikitq",
                                status="ok" if h else "failed", answer=[h["value"]] if h else []))
    source = [s for _, s in samples]
    with TemporaryDirectory() as tmp:
        temp = Path(tmp)
        write_jsonl(temp / "samples.jsonl", source)
        write_jsonl(temp / "probe/predictions.jsonl", predictions)
        values = score(temp, "probe", source, OFFICIAL)[2]
        scorer = json.loads((temp / "probe/official/scores.json").read_bytes())
    for (fold, s), row, value in zip(samples, manifest["records"], values, strict=True):
        name = "design" if fold == 0 else "internal"
        record = groups.setdefault(name, dict(n=0, emitted=0, correct=0, by_kind={}, stress=Counter()))
        record["n"] += 1
        h = row["hypothesis"]
        if not h:
            if value:
                raise ValueError("An abstention should not receive credit")
            continue
        record["emitted"] += 1
        record["correct"] += value
        bucket = record["by_kind"].setdefault(h["kind"], dict(n=0, correct=0))
        bucket["n"] += 1
        bucket["correct"] += value
        record["stress"].update("pass" if v else "fail" for v in row["stress"].values())
        rows.append(dict(fold=fold, id=s["id"], table=table_fingerprint(s["table"]),
                         kind=h["kind"], correct=value))
    return dict(protocol=digest(manifest), evaluator=scorer["source_sha256"],
                tagged=scorer["tagged_files_sha256"], reference_stream=digest(source),
                groups=groups, records=rows, scope="internal diagnostics only",
                training_approved=False)


def save(path, data):
    if not path.exists():
        with path.open("x", encoding="utf8") as f:
            json.dump(data, f, ensure_ascii=False, allow_nan=False, indent=2)
    if json.loads(path.read_bytes()) != data:
        raise ValueError(f"Refusing to replace {path}")
    print(path.name, digest(data))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("freeze", "score"))
    parser.add_argument("--binding")
    args = parser.parse_args()
    pairs = internal()
    path = ROOT / "wiki-conditions-v1.json"
    manifest = freeze(pairs)
    if args.mode == "freeze":
        save(path, manifest)
        for label, design in (("design", True), ("internal", False)):
            rows = [r for r in manifest["records"] if (r["fold"] == 0) == design and r["hypothesis"]]
            print(label, Counter(r["hypothesis"]["kind"] for r in rows),
                  Counter(x for r in rows for x in r["stress"].values()))
    else:
        if digest(manifest) != args.binding or json.loads(path.read_bytes()) != manifest:
            raise ValueError("Provide the frozen pre-score binding")
        result = evaluate(pairs, manifest)
        save(ROOT / "wiki-conditions-v1-scores.json", result)
        print(result["groups"])


if __name__ == "__main__":
    main()
