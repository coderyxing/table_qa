"""全分母、未知成本和弱命中上界不能被报告工具夸大。"""
import unittest
from copy import deepcopy
from scripts.report_role_train_study import summarize


class RoleReportTests(unittest.TestCase):
    def fixture(self):
        sample={'dataset':'tabfact','id':'synthetic','split':'train','reference':1}
        row={'dataset':'tabfact','id':'synthetic','status':'ok','answer':1,'training_approved':False,
            'generation_trace':[{'phase':'qa','response':{'input_tokens':10,'output_tokens':2,'output_limit_hit':True},'accepted':True}],
            'metrics':{'model_calls':1,'repairs':0,'phase_calls':{'qa':1},'input_tokens':10,'output_tokens':2}}
        return sample,row

    def test_weak_matches_do_not_approve_semantics_or_treat_limit_marker_as_failure(self):
        sample,row=self.fixture();report=summarize([sample],[row])
        self.assertEqual(report['qualified_trace_upper_bound'],1)
        self.assertEqual(report['semantic_qualified_traces_approved'],0)
        self.assertEqual(report['expansion_gate'],'pending_semantic_review')
        self.assertEqual(report['marked_but_mechanically_accepted_responses'],1)
        self.assertIsNone(report['false_rejection_rate'])

    def test_unknown_cost_and_failed_attempt_remain_in_denominator(self):
        sample,row=self.fixture();second={**sample,'id':'failed'};failed=deepcopy(row)
        failed.update(id='failed',status='failed',answer=None,failure_stage='declaration',failure={'type':'RuntimeError','message':'backend'})
        failed['generation_trace']=[{'phase':'declaration','response':None,'accepted':False}]
        failed['metrics'].update(input_tokens=None,output_tokens=None,phase_calls={'declaration':1})
        report=summarize([sample,second],[row,failed])
        self.assertEqual(report['weak_answer_rate'],.5)
        self.assertEqual(report['backend_no_response_attempts'],1)
        self.assertIsNone(report['all_attempt_token_and_time_totals']['input_tokens'])
        self.assertEqual(report['returned_response_token_totals_only']['input_tokens'],10)
        with self.assertRaises(ValueError):summarize([sample,second],[row])
