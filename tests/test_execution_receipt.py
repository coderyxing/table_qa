"""收据认证执行范围，不认证题意；保留平局、子域、派生域和信息不足反例。"""
from copy import deepcopy
import json
import unittest

from tableqa.core import TableState, run_plan
from tableqa.execution_receipt import replay_receipt, qa_messages, answer
from tableqa.accuracy_repair import qa_messages as original_qa
from tableqa.row_abstracts import source_rows
from tableqa.inference import public


def sample():
    return {'id': 'receipt', 'dataset': 'tabfact', 'task': 'verification', 'split': 'train',
            'question': 'A has the largest value.', 'title': 'Synthetic', 'reference': 0,
            'table': {'headers': ['Item', 'Value'], 'rows': [['A', '5'], ['B', '9'], ['C', '9']]}}


def prep(source, operations):
    state, trace = run_plan(TableState.from_table(source['table']), operations)
    return {'id': source['id'], 'dataset': source['dataset'], 'status': 'prepared',
            'operations': operations, 'trace': trace, 'evidence': sorted(state.evidence)}


class ExecutionReceiptTests(unittest.TestCase):
    def test_global_extreme_keeps_all_ties_but_does_not_certify_question(self):
        source = sample()
        plan = [{'op': 'select', 'mode': 'extreme', 'column': 'c1', 'which': 'max'}, {'op': 'abstract'}]
        receipt, _, _ = replay_receipt(source, prep(source, plan))
        step = receipt['steps'][0]
        self.assertTrue(step['full_original_row_domain'])
        self.assertEqual(step['input_row_count'], 3)
        self.assertEqual(step['numeric_extreme']['matched_value'], '9')
        self.assertEqual(step['numeric_extreme']['all_tied_rows_retained_at_this_step'], 2)
        self.assertFalse(receipt['question_semantics_verified'])
        self.assertNotIn('answer', receipt)

    def test_extreme_after_filter_is_explicitly_only_a_subset(self):
        source = sample()
        plan = [{'op': 'filter', 'column': 'c0', 'cmp': 'eq', 'value': 'A'},
                {'op': 'select', 'mode': 'extreme', 'column': 'c1', 'which': 'max'}, {'op': 'abstract'}]
        receipt, _, _ = replay_receipt(source, prep(source, plan))
        self.assertFalse(receipt['steps'][1]['full_original_row_domain'])
        self.assertEqual(receipt['steps'][1]['input_row_count'], 1)
        self.assertEqual(receipt['steps'][1]['numeric_extreme']['matched_value'], '5')

    def test_data_only_addition_keeps_old_evidence_and_system_exact(self):
        source = sample();plan = [{'op': 'sort', 'column': 'c1', 'type': 'number', 'descending': True}, {'op': 'abstract'}]
        preparation = prep(source, plan)
        state, _ = run_plan(TableState.from_table(source['table']), plan)
        old = original_qa(public(source), source_rows(public(source), state, plan), 'template')
        new, receipt, _ = qa_messages(source, preparation, 'template')
        payload = json.loads(new[1]['content']);payload.pop('execution_receipt')
        self.assertEqual(payload, json.loads(old[1]['content']))
        self.assertEqual(new[0], old[0])
        self.assertEqual(receipt['steps'][0]['ordering_type'], 'number')

    def test_group_rows_are_not_described_as_entire_original_raw_rows(self):
        source = sample()
        plan = [{'op': 'group_aggregate', 'by': ['c1'], 'aggregations': [{'fn': 'count', 'as': 'n'}]},
                {'op': 'select', 'mode': 'extreme', 'column': 'n', 'which': 'max'}, {'op': 'abstract'}]
        receipt, _, _ = replay_receipt(source, prep(source, plan))
        self.assertEqual(receipt['steps'][1]['input_domain'], 'derived_groups')
        self.assertIsNone(receipt['steps'][1]['full_original_row_domain'])

    def test_receipt_alone_cannot_recover_an_excluded_comparison_population(self):
        a = sample();a['table']['rows'] = [['A', '5'], ['B', '9']]
        b = deepcopy(a);b['table']['rows'][1][1] = '4';b['reference'] = 1
        plan = [{'op': 'filter', 'column': 'c0', 'cmp': 'eq', 'value': 'A'},
                {'op': 'select', 'mode': 'extreme', 'column': 'c1', 'which': 'max'}, {'op': 'abstract'}]
        # 两表的命题真值不同，但错误地提前删掉比较对象后，QA连收据也完全相同。
        self.assertEqual(qa_messages(a, prep(a, plan), 'template')[0], qa_messages(b, prep(b, plan), 'template')[0])

    def test_hidden_labels_do_not_change_receipt_and_forged_trace_is_rejected(self):
        source = sample();plan = [{'op': 'select', 'mode': 'extreme', 'column': 'c1', 'which': 'max'}, {'op': 'abstract'}]
        preparation = prep(source, plan)
        hidden = deepcopy(source);hidden.update(reference=1, highlighted_cells=[[99, 99]])
        self.assertEqual(qa_messages(source, preparation, 'template'), qa_messages(hidden, preparation, 'template'))
        corrupt = deepcopy(preparation);corrupt['trace'][0]['after']['rows'] = []
        with self.assertRaisesRegex(ValueError, 'replay differs'):
            qa_messages(source, corrupt, 'template')

    def test_identity_readout_does_not_add_pointless_receipt(self):
        source = sample();plan = [{'op': 'abstract'}]
        messages, receipt, _ = qa_messages(source, prep(source, plan), 'template')
        self.assertIsNone(receipt)
        self.assertNotIn('execution_receipt', json.loads(messages[1]['content']))

    def test_prepared_label_cannot_disguise_an_unfinished_plan(self):
        source = sample()
        incomplete = prep(source, [{'op': 'sort', 'column': 'c1', 'type': 'number'}])
        with self.assertRaisesRegex(ValueError, 'completed evidence boundary'):
            replay_receipt(source, incomplete)

    def test_answer_repairs_preserve_receipt_and_share_the_original_budget(self):
        from tableqa.accuracy_repair import prepare
        from tableqa.models import ReplayModel
        from scripts.run_accuracy_study import cfg
        source = sample()
        operations = {'operations': [
            {'op': 'Select_key_rows', 'mode': 'extreme', 'column': 'c1', 'which': 'max'},
            {'op': 'Generate_key_rows_abstract'}]}
        preparation = prepare(source, ReplayModel([operations]), cfg(), 'R2')
        result = answer(source, preparation, ReplayModel([{'answer': []}, {'answer': 0}]), cfg())
        self.assertEqual(result['status'], 'ok')
        self.assertEqual(result['metrics']['qa']['model_calls'], 2)
        self.assertEqual(result['metrics']['repairs'], 1)
        first, second = result['generation_trace']
        a = json.loads(first['messages'][1]['content'])
        b = json.loads(second['messages'][1]['content'])
        self.assertEqual(a['execution_receipt'], b['execution_receipt'])
        self.assertIn('repair_feedback', b)
        used = prepare(source, ReplayModel(['{}', operations]), cfg(), 'R2')
        failed = answer(source, used, ReplayModel([{'answer': []}]), cfg())
        self.assertEqual(failed['status'], 'failed')
        self.assertEqual(failed['metrics']['qa']['model_calls'], 1)
        self.assertEqual(failed['metrics']['repairs'], 1)

    def test_original_plan_failure_does_not_call_qa_or_teacher(self):
        from tableqa.accuracy_repair import prepare
        from tableqa.models import ReplayModel
        from scripts.run_accuracy_study import cfg
        source = sample()
        failed = prepare(source, ReplayModel(['{}', '{}']), cfg(), 'R2')
        result = answer(source, failed, ReplayModel([]), cfg())
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(result['failure_stage'], 'preparation')
        self.assertEqual(result['metrics']['qa']['model_calls'], 0)
        self.assertEqual(result['new_teacher_calls'], 0)


if __name__ == '__main__':
    unittest.main()
