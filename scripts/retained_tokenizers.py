"""Load the two retained local tokenizer snapshots for offline replay."""
import hashlib
import json
from pathlib import Path


CACHE = Path("runs/hitab-extension-20261117")
VERIFIED = {
    "teacher": "28a89918276b7e121208b34e0f2f29e459440cf43047332a90250bf83a134db9",
    "qa": "e2eafd1941ce1ccd88b69a983f8b77fe0b1247551a2560999fd9ddec33bd3a63",
}


def verify(role, root=CACHE):
    if role not in VERIFIED:
        raise ValueError("Unknown tokenizer role")
    folder = root / (role + "-tokenizer")
    raw = (folder / "verification.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != VERIFIED[role]:
        raise ValueError("Tokenizer manifest changed")
    for name, record in json.loads(raw)["files"].items():
        if hashlib.sha256((folder / name).read_bytes()).hexdigest() != record["sha256"]:
            raise ValueError("Tokenizer file changed: " + name)
    return folder


def load(role):
    from transformers import AutoTokenizer
    return AutoTokenizer.from_pretrained(verify(role), local_files_only=True)
