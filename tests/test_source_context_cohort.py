"""阶段边界明确登记，避免一次宽松分派把训练题或test伪装成开发。"""
import unittest
from scripts.run_source_context_pilot import cohort_split


class SourceContextCohortTests(unittest.TestCase):
    def test_two_explicit_cohorts_have_distinct_required_splits(self):
        self.assertEqual(cohort_split('fixed-plan-full-source-context-train-pilot-v1'),'train')
        self.assertEqual(cohort_split('fixed-plan-full-source-context-original-development-v1'),'validation')

    def test_unknown_or_unregistered_confirmation_test_scope_is_rejected(self):
        for method in ['test','confirmation','original-development','',None]:
            with self.subTest(method=method),self.assertRaises(ValueError):cohort_split(method)


if __name__=='__main__':unittest.main()
