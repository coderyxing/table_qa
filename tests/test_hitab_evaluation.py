"""对实际固定官方源码验证判分，而不是重写一个近似匹配器。"""
from pathlib import Path
import shutil
import tempfile
import unittest
from tableqa.hitab_evaluation import OfficialHiTabScorer,OFFICIAL_BLOBS


SOURCE=Path(__file__).resolve().parents[1]/'runs/hitab-extension-20261117/raw'


@unittest.skipUnless(all((SOURCE/name).exists() for name in OFFICIAL_BLOBS),
                     'download pinned official HiTab scorer sources first')
class HiTabEvaluationTests(unittest.TestCase):
    def test_official_order_numeric_and_text_boundaries(self):
        scorer=OfficialHiTabScorer(SOURCE)
        self.assertEqual(scorer.protocol()['self_checks_passed'],10)
        self.assertEqual(scorer.score(['B','A'],['a','b']),0)
        self.assertEqual(scorer.score(['12%'],[12]),1)
        self.assertEqual(scorer.score(['12%'],[.12]),0)
        self.assertEqual(scorer.score(['1,234'],[1234]),1)
        self.assertEqual(scorer.score([[1],[2]],[1,2]),1)
        scorer.verify_sources()

    def test_failed_and_empty_predictions_stay_in_denominator(self):
        scorer=OfficialHiTabScorer(SOURCE)
        self.assertEqual(scorer.score([1],[1],status='failed'),0)
        self.assertEqual(scorer.score([],[1]),0)
        with self.assertRaisesRegex(ValueError,'reference'):scorer.score([1],[])
        with self.assertRaisesRegex(ValueError,'status'):scorer.score([1],[1],status='unknown')

    def test_source_mutation_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            for name in OFFICIAL_BLOBS:
                (root/name).parent.mkdir(parents=True,exist_ok=True)
                shutil.copy2(SOURCE/name,root/name)
            scorer=OfficialHiTabScorer(root)
            path=root/'qa/table/utils.py';path.write_bytes(path.read_bytes()+b'\n')
            with self.assertRaisesRegex(ValueError,'changed'):scorer.verify_sources()
            with self.assertRaisesRegex(ValueError,'Git blob'):OfficialHiTabScorer(root)
