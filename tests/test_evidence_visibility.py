"""结构审计不把缺失复查信息误当错误计划，也不静默丢弃失败题。"""
import unittest
from copy import deepcopy
from tableqa.accuracy_repair import qa_messages
from tableqa.core import TableState, run_plan
from tableqa.evidence_visibility import inspect_preparation
from tableqa.row_abstracts import source_rows


def prepared(operations):
    _, trace = run_plan(TableState.from_table({'headers': ['Name', 'Value'],
        'rows': [['A', 2], ['B', 8]]}), operations)
    return {'status': 'prepared', 'operations': operations, 'trace': trace}


class EvidenceVisibilityTests(unittest.TestCase):
    def test_filtered_count_loses_predicate_but_is_not_declared_wrong(self):
        p = prepared([{'op': 'filter', 'column': 'c1', 'cmp': 'ge', 'value': 6, 'type': 'number'},
                      {'op': 'group_aggregate', 'by': [], 'aggregations': [{'fn': 'count', 'as': 'n'}]},
                      {'op': 'abstract'}])
        report = inspect_preparation(p)
        self.assertTrue(report['predicate_recheck_data_missing'])
        self.assertTrue(report['has_count_rows_aggregation'])
        self.assertEqual(report['semantic_correctness'], 'not_assessed')
        self.assertFalse(report['training_approved'])

    def test_kept_column_and_empty_result_are_distinguished(self):
        p = prepared([{'op': 'filter', 'column': 'c1', 'cmp': 'ge', 'value': 99, 'type': 'number'},
                      {'op': 'abstract'}])
        report = inspect_preparation(p)
        self.assertFalse(report['predicate_recheck_data_missing'])
        self.assertTrue(report['empty_final_evidence'])

    def test_reused_id_does_not_restore_original_predicate_column(self):
        p = prepared([{'op': 'filter', 'column': 'c1', 'cmp': 'ge', 'value': 6, 'type': 'number'},
                      {'op': 'group_aggregate', 'by': [], 'aggregations': [{'fn': 'count', 'as': 'c1'}]},
                      {'op': 'abstract'}])
        self.assertTrue(inspect_preparation(p)['predicate_recheck_data_missing'])

    def test_failure_retained_and_incomplete_preparation_rejected(self):
        self.assertEqual(inspect_preparation({'status': 'failed'})['status'], 'failed')
        with self.assertRaises(ValueError):
            inspect_preparation(prepared([{'op': 'sort', 'column': 'c1'}]))

    def test_bare_count_collides_across_different_question_truths(self):
        # 第一世界正确筛选，第二世界漏掉条件；都输出count=3。
        # 这是信息不足的CPU见证，不是模型已犯错的统计证据。
        base = {'id': 'witness', 'dataset': 'wikitq', 'task': 'short', 'split': 'train',
                'question': 'How many entries have Measure at least 6?', 'title': 'Synthetic',
                'table': {'headers': ['Entity', 'Measure'], 'rows': [['A', 7], ['B', 8], ['C', 9]]}}
        other = deepcopy(base); other['table']['rows'] = [['A', 1], ['B', 2], ['C', 3]]
        aggregate = [{'op': 'group_aggregate', 'by': [], 'aggregations': [{'fn': 'count', 'as': 'n'}]},
                     {'op': 'abstract'}]
        messages = []
        for sample, operations in [(base, [{'op': 'filter', 'column': 'c1', 'cmp': 'ge',
                                          'value': 6, 'type': 'number'}] + aggregate), (other, aggregate)]:
            state, _ = run_plan(TableState.from_table(sample['table']), operations)
            messages.append(qa_messages(sample, source_rows(sample, state, operations), 'template'))
        self.assertEqual(messages[0], messages[1])
        self.assertEqual([sum(r[1] >= 6 for r in s['table']['rows']) for s in (base, other)], [3, 0])


if __name__ == '__main__':
    unittest.main()
