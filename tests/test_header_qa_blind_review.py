"""盲审公开内容不得混入私有映射、参考或未签认的通过结论。"""
import json
import unittest
from scripts.package_header_qa_blind_review import build


class HeaderBlindReviewTests(unittest.TestCase):
    def fixture(self):
        s = [{'id': 'PRIVATE_ID', 'dataset': 'fetaqa', 'split': 'validation', 'question': 'A?',
              'table': {'headers': ['Name'], 'rows': [['A']]}, 'reference': 'PRIVATE_REFERENCE'}]
        a = [{'id': 'PRIVATE_ID', 'status': 'ok', 'answer': 'A', 'method': 'PRIVATE_BASELINE'}]
        b = [{'id': 'PRIVATE_ID', 'status': 'failed', 'answer': None, 'method': 'PRIVATE_CANDIDATE'}]
        return s, a, b

    def test_public_material_has_no_reference_method_or_source_id_and_is_unreviewed(self):
        cases, labels, private = build(*self.fixture())
        self.assertNotIn('PRIVATE_', json.dumps([cases, labels]))
        self.assertIn('PRIVATE_REFERENCE', json.dumps(private))
        self.assertFalse(labels[0]['review_complete'])
        self.assertIsNone(labels[0]['A']['supported'])
        self.assertIsNone(labels[0]['human_reviewer'])
        self.assertIn(None, [cases[0]['answer_A'], cases[0]['answer_B']])

    def test_missing_failed_question_cannot_be_silently_dropped(self):
        s, a, _ = self.fixture()
        with self.assertRaises(ValueError):
            build(s, a, [])


if __name__ == '__main__':
    unittest.main()
