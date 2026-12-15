"""显式输入/输出域执行与失败原子性；不用真实评测题编写规则。"""
import unittest
from tableqa.condition_domains import run_domain_contracted_block
from tableqa.contracts import ContractError, ObligationTracker, run_contracted_block
from tableqa.core import TableState


class ExplicitDomainTests(unittest.TestCase):
    def fixture(self):
        state = TableState.from_table({'headers':['name'],'rows':[['A'],['B']]})
        op = {'op':'filter','column':'c0','cmp':'eq','value':'A'}
        tracker = ObligationTracker.from_question('Only A', [
            {'id':'name','quote':'A','question_span':[5,6],'operation':op}])
        domains = [{'condition_id':'name','status':'resolved',
                    'input_rows':['r0','r1'],'output_rows':['r0']}]
        return state, op, tracker, domains

    def run_explicit(self, state, op, tracker, domains):
        return run_domain_contracted_block(state,[op],tracker,declarations=domains,
                                           source_row_ids=frozenset({'r0','r1'}))

    def test_input_output_distinct_and_legacy_unchanged(self):
        state, op, tracker, domains = self.fixture()
        result, finished, trace = self.run_explicit(state, op, tracker, domains)
        self.assertEqual(result.row_ids, ['r0'])
        self.assertEqual(finished.report()['pending_ids'], [])
        self.assertEqual(trace[0]['condition_domains']['input_row_ids'], ['r0','r1'])
        with self.assertRaises(ContractError):
            run_contracted_block(state,[op],tracker,row_domains={'name':{'r0'}})

    def test_output_failure_does_not_commit(self):
        state, op, tracker, domains = self.fixture()
        signature = state.signature()
        domains[0]['output_rows'] = ['r1']
        with self.assertRaises(ContractError) as context:
            self.run_explicit(state, op, tracker, domains)
        self.assertEqual(context.exception.operation_index, 0)
        self.assertEqual(state.signature(), signature)
        self.assertEqual(tracker.report()['fulfilled_conditions'], 0)

    def test_unresolved_missing_or_unknown_sources_rejected(self):
        state, op, tracker, domains = self.fixture()
        with self.assertRaises(ContractError): self.run_explicit(state, op, tracker, [])
        domains[0]['status'] = 'unresolved'
        with self.assertRaises(ContractError): self.run_explicit(state, op, tracker, domains)
        domains[0]['status'] = 'resolved'
        domains[0]['output_rows'] = ['r999']
        with self.assertRaises(ContractError): self.run_explicit(state, op, tracker, domains)
