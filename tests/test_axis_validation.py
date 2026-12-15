import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from hashlib import sha256
import json

from scripts import retained_tokenizers
from scripts.audit_axis_effect import verify_totals
from tableqa.clustered import paired_accuracy


class TestAxisValidation(unittest.TestCase):
    def test_snapshot_and_file_checked_separately(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp) / "qa-tokenizer"
            folder.mkdir()
            data = b"small tokenizer fixture"
            raw = json.dumps({"files": {"vocab": {"sha256": sha256(data).hexdigest()}}}).encode()
            (folder / "verification.json").write_bytes(raw)
            (folder / "vocab").write_bytes(data)
            with self.assertRaisesRegex(ValueError, "manifest"):
                retained_tokenizers.verify("qa", Path(tmp))
            with patch.dict(retained_tokenizers.VERIFIED, qa=sha256(raw).hexdigest()):
                self.assertEqual(retained_tokenizers.verify("qa", Path(tmp)), folder)
                (folder / "vocab").write_bytes(data + b"!")
                with self.assertRaisesRegex(ValueError, "file changed"):
                    retained_tokenizers.verify("qa", Path(tmp))

    def test_full_denominator_and_call_totals(self):
        samples = [dict(dataset="hitab", id=str(i), table_id=str(i),
                        table={"headers": ["value"], "rows": [[i]]}) for i in range(4)]
        a, b = [1, 0, 1, 0], [1, 1, 0, 0]
        details = [dict(id=s["id"], eligible=i in (1, 2), control=a[i], candidate=b[i])
                   for i, s in enumerate(samples)]
        calls = [dict(id=str(i), fallback=i == 2, teacher_calls=1, qa_calls=1,
                      control_qa_calls=1) for i in (1, 2)]
        report = dict(n=4, control=2, candidate=2, eligible=2, exposed_correct=1, costs=calls,
                      fallbacks=1, prepared=1, paired=paired_accuracy(samples, a, b),
                      wins=1, losses=1, details=details)
        self.assertEqual(verify_totals(report, samples, calls)["n_questions"], 4)
        for field in ("eligible", "wins", "losses", "exposed_correct", "fallbacks", "candidate", "n"):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "totals"):
                verify_totals(dict(report, **{field: 100}), samples, calls)
        bad = deepcopy(report)
        bad["costs"][0]["qa_calls"] = 2
        with self.assertRaisesRegex(ValueError, "call counts"):
            verify_totals(bad, samples, calls)
