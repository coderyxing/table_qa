"""Offline, method-masked answer review for the sealed FeTaQA validation cohort."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from scripts.package_header_qa_blind_review import build
from tableqa.data import digest, read_jsonl

ROOT = Path("runs/literature-development-20261210/fresh-v1")
BINDING = "4f57bd30b7fda093ba89b127ae2ce1c2cbd8e857983bff4c45db975cbb04ee0a"
SEEDS = {"A": 28161, "B": 29167}
ARMS = ("original", "direct", "improved")
VERDICTS = ("yes", "no", "uncertain")
SCHEMA = "fetaqa-masked-evaluation-v1"


def load():
    raw = (ROOT / "verified-fetaqa.json").read_bytes()
    if sha256(raw).hexdigest() != BINDING:
        raise ValueError("Unexpected FeTaQA verification")
    report = json.loads(raw)
    samples = read_jsonl(ROOT / "inputs/fetaqa/samples.jsonl")
    if (len(samples) != 100 or digest(samples) != report["samples"]
            or report["ids"] != [s["id"] for s in samples]):
        raise ValueError("Unexpected samples")
    arms = {a: [] for a in ARMS}
    for i, s in enumerate(samples):
        doc = json.loads((ROOT / f"results/fetaqa/answer-{i}.json").read_bytes())
        if doc["checksum"] != digest([doc["binding"], doc["result"]]):
            raise ValueError("Prediction checksum changed")
        for arm in ARMS:
            p = doc["result"][arm]
            if (p["id"], p["dataset"]) != (s["id"], "fetaqa"):
                raise ValueError("Mismatched prediction")
            arms[arm].append(p)
    if digest(arms) != report["predictions"]:
        raise ValueError("Verification does not cover these answers")
    return samples, arms


def packet(samples, arms, reviewer):
    """Use one judgment per exact string per question. Keep missing originals separate."""
    cases, _, private = build(samples, arms["direct"], arms["improved"], SEEDS[reviewer])
    public, key = [], {}
    originals = {p["id"]: p for p in arms["original"]}
    if len(originals) != len(samples) or len(arms["original"]) != len(samples):
        raise ValueError("Missing or duplicate originals")
    for i, (case, mapping) in enumerate(zip(cases, private, strict=True)):
        source = mapping["source_id"]
        original = originals[source]
        item = {k: case[k] for k in ("question", "table_title", "table")}
        item["answers"] = []
        ids = {"original": None}
        for option in ("A", "B"):
            record = mapping[option]
            text = case["answer_" + option]
            if record["status"] != "ok" or not isinstance(text, str) or not text.strip():
                raise ValueError("Expected successful direct and recovery answers")
            name = {"baseline": "direct", "candidate": "improved"}[record["method"]]
            prior = next((entry for entry in item["answers"] if entry["text"] == text), None)
            if prior is None:
                prior = {"id": f"{reviewer}-{i + 1:03d}-{len(item['answers']) + 1}", "text": text}
                item["answers"].append(prior)
            ids[name] = prior["id"]
            if name == "improved" and original["status"] == "ok":
                if digest(original) != record["prediction_hash"]:
                    raise ValueError("Unexpected changed original")
                ids["original"] = prior["id"]
        if original["status"] not in ("ok", "failed"):
            raise ValueError("Unknown original status")
        public.append(item)
        key[source] = ids
    doc = dict(schema=SCHEMA, reviewer=reviewer, items=public)
    return dict(doc, binding=digest(doc)), key


def render(doc):
    template = Path(__file__).with_name("fetaqa_review.html").read_text(encoding="utf8")
    if template.count("__REVIEW_DATA__") != 1:
        raise ValueError("Missing data slot")
    data = json.dumps(doc, allow_nan=False, ensure_ascii=False).replace("<", "\\u003c")
    return template.replace("__REVIEW_DATA__", data)


def collect(doc, key, reply):
    if set(reply) != {"schema", "reviewer", "binding", "name", "ratings"}:
        raise ValueError("Unexpected response fields")
    if any(reply[k] != doc[k] for k in ("schema", "reviewer", "binding")):
        raise ValueError("Wrong packet identity")
    if not isinstance(reply["name"], str) or not reply["name"].strip():
        raise ValueError("A reviewer identity is required")
    values = reply["ratings"]
    expected = {v["id"] for item in doc["items"] for v in item["answers"]}
    if not isinstance(values, dict) or set(values) != expected:
        raise ValueError("Complete answer coverage required")
    for v in values.values():
        if (not isinstance(v, dict) or set(v) != {"supported", "complete", "note"}
                or v["supported"] not in VERDICTS or v["complete"] not in VERDICTS
                or not isinstance(v["note"], str) or not v["note"].strip()):
            raise ValueError("Missing answer judgment or source explanation")
    decoded = {src: {name: values[ref] if ref else None for name, ref in ids.items()}
               for src, ids in key.items()}
    return reply["name"].strip(), decoded


def combine(samples, arms, replies):
    """No automatic agreement on disputed or uncertain answers. Never create training labels."""
    (one, a), (two, b) = [collect(*packet(samples, arms, who), replies[who]) for who in SEEDS]
    if one.casefold() == two.casefold():
        raise ValueError("Two different reviewer identities required")
    counts, rows = {}, []
    for arm in ARMS:
        counter = Counter()
        for s in samples:
            uid = s["id"]
            left, right = a[uid][arm], b[uid][arm]
            if (left is None) != (right is None):
                raise ValueError("Coverage mismatch")
            if left is None:
                decision = "no_output"
            elif any(left[k] != right[k] for k in ("supported", "complete")):
                decision = "disagreement"
            elif "uncertain" in (left["supported"], left["complete"]):
                decision = "uncertain"
            elif left["supported"] == "no":
                decision = "unsupported"
            elif left["complete"] == "no":
                decision = "incomplete"
            else:
                decision = "both_supported_and_complete"
            counter[decision] += 1
            rows.append(dict(id=uid, arm=arm, A=left, B=right, decision=decision))
        counts[arm] = dict(counter)
    return dict(schema=SCHEMA, n=len(samples), response_digest=digest(replies), reviewers=[one, two],
                level="answer", purpose="evaluation only", counts=counts, rows=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("export", "merge"))
    parser.add_argument("output", type=Path)
    parser.add_argument("--replies", type=Path, nargs=2)
    args = parser.parse_args()
    samples, arms = load()
    if args.command == "export":
        if args.replies:
            parser.error("export does not take replies")
        args.output.mkdir(parents=True, exist_ok=True)
        for who in SEEDS:
            doc, _ = packet(samples, arms, who)
            data = render(doc).encode("utf8")
            path = args.output / f"review-{who}.html"
            if path.exists():
                if path.read_bytes() != data:
                    raise ValueError("Changed export, keep existing copy and use a new folder")
            else:
                with path.open("xb") as f:
                    f.write(data)
            print(who, len(doc["items"]), sum(len(c["answers"]) for c in doc["items"]), doc["binding"])
    else:
        if not args.replies:
            parser.error("merge requires --replies with A and B in order")
        def unique(pairs):
            obj = dict(pairs)
            if len(obj) != len(pairs):
                raise ValueError("Duplicate JSON keys")
            return obj
        replies = {who: json.loads(path.read_bytes(), object_pairs_hook=unique)
                   for who, path in zip(SEEDS, args.replies, strict=True)}
        report = combine(samples, arms, replies)
        with args.output.open("x", encoding="utf8") as f:
            json.dump(report, f, indent=2, ensure_ascii=False, allow_nan=False)
        print(report["counts"])


if __name__ == "__main__":
    main()
